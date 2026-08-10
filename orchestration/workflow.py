import logging
import asyncio
from typing import Dict, Any, Optional
from models.telemetry import AnomalyCandidate
from models.incident import IncidentEvent, IncidentStatus
from models.diagnosis import DiagnosisReport
from models.approval import ApprovalDecisionPayload
from agents.monitoring import MonitoringAgent
from agents.diagnosis import DiagnosisAgent
from agents.remediation import RemediationAgent
from agents.verification import VerificationAgent
from tools.production import apply_approved_production_remediation
from orchestration.a2a_dispatcher import a2a_dispatcher
from azure_services.service_bus import ServiceBusClient
from config.settings import settings

logger = logging.getLogger("ai_sre.orchestration.workflow")

class WorkflowOrchestrator:
    def __init__(self):
        self.monitoring_agent = MonitoringAgent()
        self.diagnosis_agent = DiagnosisAgent()
        self.remediation_agent = RemediationAgent()
        self.verification_agent = VerificationAgent()
        self.service_bus = ServiceBusClient()

    async def initialize_agents(self):
        """
        Ensures persistent Microsoft Foundry Agents are registered in the Foundry project.
        """
        await self.monitoring_agent.initialize()
        await self.diagnosis_agent.initialize()
        await self.remediation_agent.initialize()
        await self.verification_agent.initialize()

    async def handle_anomaly_candidate(self, candidate: AnomalyCandidate) -> Optional[IncidentEvent]:
        """
        Runs Monitoring Agent evaluation on an anomaly candidate.
        Dispatches A2A message to Service Bus if an incident is confirmed.
        """
        await self.initialize_agents()
        incident = await self.monitoring_agent.evaluate_anomaly(candidate)
        if incident:
            # Dispatch A2A Message from MonitoringAgent to DiagnosisAgent
            await a2a_dispatcher.send_a2a_message(
                sender="MonitoringAgent",
                receiver="DiagnosisAgent",
                correlation_id=incident.correlation_id,
                payload_type="IncidentEvent",
                payload=incident.model_dump(mode="json"),
                target_queue=settings.INCIDENT_QUEUE
            )
        return incident

    async def process_incident(self, incident: IncidentEvent) -> Dict[str, Any]:
        """
        Executes A2A pipeline: Diagnosis Agent -> Remediation Agent -> Sandbox Testing -> Human Approval Submission.
        """
        logger.info(f"A2A WORKFLOW: Processing Incident '{incident.incident_id}' (severity={incident.severity.value})")

        # Step 1: Diagnosis Agent Investigation
        diagnosis: DiagnosisReport = await self.diagnosis_agent.diagnose_incident(incident)

        # Dispatch A2A Message from DiagnosisAgent to RemediationAgent
        await a2a_dispatcher.send_a2a_message(
            sender="DiagnosisAgent",
            receiver="RemediationAgent",
            correlation_id=incident.correlation_id,
            payload_type="DiagnosisReport",
            payload=diagnosis.model_dump(mode="json"),
            target_queue=settings.INCIDENT_QUEUE
        )

        # Step 2: Remediation Agent Sandbox Execution & Approval Submission
        rem_result = await self.remediation_agent.process_remediation_pipeline(
            diagnosis=diagnosis,
            severity=incident.severity
        )

        return {
            "incident_id": incident.incident_id,
            "diagnosis": diagnosis.model_dump(mode="json"),
            "remediation_result": rem_result
        }

    async def handle_human_decision(
        self,
        decision: ApprovalDecisionPayload,
        remediation_type: str,
        parameters: Dict[str, Any],
        root_cause: str
    ) -> Dict[str, Any]:
        """
        Executes Production Remediation and Verification Agent audit after Human Approval.
        """
        incident_id = decision.incident_id
        
        if not decision.approved:
            logger.warning(f"A2A WORKFLOW: Incident '{incident_id}' REJECTED by human operator ({decision.approver}). Production untouched.")
            return {
                "status": "rejected",
                "incident_id": incident_id,
                "summary": "Human operator rejected proposed remediation. Production remains unmodified."
            }

        logger.info(f"A2A WORKFLOW: Incident '{incident_id}' APPROVED by human operator ({decision.approver}). Applying Production Remediation...")

        # Step 1: Apply Approved Production Remediation with Token Verification
        prod_apply_res = await apply_approved_production_remediation(
            approval_token=decision.approval_token,
            incident_id=incident_id,
            remediation_type=remediation_type,
            parameters=parameters
        )

        # Step 2: Verification Agent Audit
        resolution_report = await self.verification_agent.verify_incident_recovery(
            incident_id=incident_id,
            correlation_id=decision.approval_id,
            remediation_type=remediation_type,
            root_cause=root_cause,
            observation_duration_seconds=settings.PROD_VERIFICATION_WINDOW_SECONDS
        )

        # Dispatch A2A Message from VerificationAgent to ControlPlane
        await a2a_dispatcher.send_a2a_message(
            sender="VerificationAgent",
            receiver="ControlPlane",
            correlation_id=decision.approval_id,
            payload_type="ResolutionReport",
            payload=resolution_report.model_dump(mode="json"),
            target_queue=settings.APPROVAL_QUEUE
        )

        # Trigger Discord notification for verification result
        from telemetry.discord_notifier import discord_notifier
        try:
            await discord_notifier.notify_verification_result(resolution_report)
        except Exception as ex:
            logger.warning(f"Failed to post verification result to Discord: {ex}")

        return {
            "status": "completed",
            "incident_id": incident_id,
            "production_remediation": prod_apply_res.model_dump(mode="json"),
            "resolution_report": resolution_report.model_dump(mode="json")
        }
