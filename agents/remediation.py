import logging
from typing import Dict, Any
from agents.base import BaseAgent
from models.diagnosis import DiagnosisReport
from models.approval import ApprovalRequestPayload
from models.incident import SeverityLevel
from tools.sandbox import apply_sandbox_remediation, run_sandbox_validation
from tools.approval import submit_approval_request

logger = logging.getLogger("ai_sre.agents.remediation")

REMEDIATION_SYSTEM_PROMPT = """
You are the AI Remediation Agent for an enterprise production microservice platform.
Your objective:
1. Review an incoming DiagnosisReport.
2. Select a candidate remediation strictly from the authorized remediation catalog:
   - restore_known_good_config
   - clear_cache
   - toggle_circuit_breaker
   - restart_service
3. Apply the candidate remediation ONLY in the isolated Sandbox environment.
4. Run automated sandbox validation tests to verify fix efficacy.
5. If sandbox validation passes, build a structured ApprovalRequest payload for human operators.
6. NEVER execute unvalidated production remediations.
"""

class RemediationAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            name="RemediationAgent",
            system_instructions=REMEDIATION_SYSTEM_PROMPT
        )

    async def process_remediation_pipeline(
        self,
        diagnosis: DiagnosisReport,
        severity: SeverityLevel = SeverityLevel.HIGH
    ) -> Dict[str, Any]:
        """
        Executes candidate remediation on Sandbox, validates recovery, and submits Approval Request.
        """
        logger.info(f"RemediationAgent processing candidate fix for incident '{diagnosis.incident_id}'")

        ctx = {
            "probable_root_cause": diagnosis.probable_root_cause,
            "evidence": diagnosis.supporting_evidence
        }

        tools = [
            {"name": "apply_sandbox_remediation", "description": "Apply candidate fix strictly to isolated Sandbox container", "parameters": {"type": "object", "properties": {"remediation_type": {"type": "string"}, "parameters": {"type": "object"}}}},
            {"name": "run_sandbox_validation", "description": "Run automated regression test suite on Sandbox container", "parameters": {"type": "object", "properties": {"test_suite": {"type": "string"}}}}
        ]
        executors = {
            "apply_sandbox_remediation": apply_sandbox_remediation,
            "run_sandbox_validation": run_sandbox_validation
        }

        prompt = f"Synthesize candidate remediation for root cause: {diagnosis.probable_root_cause}"

        reasoning = await self.execute_reasoning(
            prompt=prompt,
            correlation_id=diagnosis.correlation_id,
            context_data=ctx,
            available_tools=tools,
            tool_executors=executors
        )

        rem_type = str(reasoning.get("remediation_type", "restore_known_good_config"))
        params = reasoning.get("parameters", {"target_version": "v1.0.0"})
        if not isinstance(params, dict):
            params = {"target_version": "v1.0.0"}
        explanation = str(reasoning.get("explanation", "Restores validated configuration baseline."))
        risk_assessment = str(reasoning.get("risk_assessment", "LOW: Applied safely within container environment."))
        expected_impact = str(reasoning.get("expected_prod_impact", "Full recovery of latency and error rates to nominal baselines."))

        # Step 1: Apply Candidate Patch ONLY in Sandbox
        logger.info(f"RemediationAgent applying candidate patch to SANDBOX ({rem_type}, params={params})")
        sandbox_apply_res = await apply_sandbox_remediation(rem_type, params)

        # Step 2: Execute Sandbox Automated Validation Suite
        logger.info("RemediationAgent executing Sandbox Validation Suite...")
        validation_res = await run_sandbox_validation(test_suite="full_regression")

        if not validation_res.is_successful:
            logger.error(f"Sandbox Validation FAILED for incident {diagnosis.incident_id}. Aborting human approval request.")
            return {
                "status": "sandbox_validation_failed",
                "incident_id": diagnosis.incident_id,
                "sandbox_validation": validation_res.model_dump(mode="json")
            }

        logger.info(f"Sandbox Validation PASSED ({validation_res.tests_passed} checks passed). Submitting Human Approval Request.")

        # Step 3: Submit Human Approval Request to Service Bus
        approval_sub = await submit_approval_request(
            incident_id=diagnosis.incident_id,
            correlation_id=diagnosis.correlation_id,
            severity=severity,
            symptoms=diagnosis.supporting_evidence,
            root_cause_summary=diagnosis.probable_root_cause,
            confidence=diagnosis.confidence_score,
            evidence=diagnosis.supporting_evidence,
            proposed_remediation={"remediation_type": rem_type, "parameters": params},
            why_remediation_should_work=explanation,
            sandbox_changes=sandbox_apply_res,
            sandbox_validation=validation_res,
            risk_assessment=risk_assessment,
            expected_prod_impact=expected_impact,
            rollback_information="Rollback via automated deployment pipeline to previous image tag."
        )

        return {
            "status": "approval_submitted",
            "incident_id": diagnosis.incident_id,
            "approval_id": approval_sub.get("approval_id"),
            "sandbox_validation": validation_res.model_dump(mode="json")
        }
