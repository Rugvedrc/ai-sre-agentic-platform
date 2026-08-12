import logging
from datetime import datetime
from typing import Dict, Any
from agents.base import BaseAgent
from models.incident import IncidentStatus, IncidentResolutionReport
from tools.production import verify_production_health

logger = logging.getLogger("ai_sre.agents.verification")

VERIFICATION_SYSTEM_PROMPT = """
You are the AI Verification Agent for an enterprise production microservice platform.
Your objective:
1. Conduct an independent post-remediation audit of production service telemetry following an applied patch.
2. Confirm error rates, latency, and CPU/memory metrics have returned to nominal SLA baselines.
3. Emit a final IncidentResolutionReport closing or escalating the incident.
"""

class VerificationAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            name="VerificationAgent",
            system_instructions=VERIFICATION_SYSTEM_PROMPT
        )

    async def verify_incident_recovery(
        self,
        incident_id: str,
        correlation_id: str,
        remediation_type: str,
        root_cause: str,
        observation_duration_seconds: int = 5
    ) -> IncidentResolutionReport:
        """
        Executes independent post-remediation health telemetry verification.
        """
        logger.info(f"VerificationAgent starting post-remediation health audit for incident '{incident_id}'")

        # Independent health inspection tool call
        health_res = await verify_production_health(incident_id, observation_duration_seconds)
        is_recovered = health_res.get("recovered", False)

        ctx = {
            "health_ok": is_recovered,
            "health_res": health_res
        }

        tools = [
            {"name": "verify_production_health", "description": "Audit production service health and telemetry baselines post-remediation", "parameters": {"type": "object", "properties": {"incident_id": {"type": "string"}, "observation_duration_seconds": {"type": "integer"}}}}
        ]
        executors = {
            "verify_production_health": verify_production_health
        }

        prompt = f"Verify recovery for Incident {incident_id}. Telemetry status: {health_res.get('summary')}"
        reasoning = await self.execute_reasoning(
            prompt=prompt,
            correlation_id=correlation_id,
            context_data=ctx,
            available_tools=tools,
            tool_executors=executors
        )

        final_status = IncidentStatus.CLOSED if is_recovered else IncidentStatus.ESCALATED

        report = IncidentResolutionReport(
            incident_id=incident_id,
            resolved_at=datetime.utcnow(),
            final_status=final_status,
            root_cause_summary=root_cause,
            remediation_type=remediation_type,
            post_verification_successful=is_recovered,
            recovery_time_seconds=float(observation_duration_seconds),
            audit_summary=[
                f"Production remediation applied ({remediation_type}).",
                f"Post-verification observation: {health_res.get('summary')}",
                f"Final Incident Status: {final_status.value}"
            ]
        )

        logger.info(f"VerificationAgent COMPLETED VERIFICATION for incident '{incident_id}': Final Status={final_status.value}")
        return report
