import logging
from typing import Dict, Any, Optional
from models.telemetry import AnomalyCandidate
from models.incident import IncidentEvent
from models.approval import ApprovalDecisionPayload
from agents.monitoring import MonitoringAgent
from agents.manager import MagenticManagerAgent
from orchestration.a2a_dispatcher import a2a_dispatcher
from config.settings import settings

logger = logging.getLogger("ai_sre.orchestration.workflow")

class WorkflowOrchestrator:
    """
    Enterprise Workflow Orchestrator driven by LangGraph Lead Orchestrator Manager Agent.
    """
    def __init__(self):
        self.monitoring_agent = MonitoringAgent()
        self.manager_agent = MagenticManagerAgent()

    async def initialize_agents(self):
        """Ensures LangGraph SRE Agent specs and StateGraph workflow are initialized."""
        await self.monitoring_agent.initialize()
        await self.manager_agent.initialize_all_agents()

    async def handle_anomaly_candidate(self, candidate: AnomalyCandidate) -> Optional[IncidentEvent]:
        """
        Runs Monitoring Agent evaluation on an anomaly candidate.
        Dispatches A2A message to Service Bus if an incident is confirmed.
        """
        await self.initialize_agents()
        incident = await self.monitoring_agent.evaluate_anomaly(candidate)
        if incident:
            # Dispatch Magentic A2A Message from MonitoringAgent to LeadOrchestrator
            await a2a_dispatcher.dispatch_task_assignment(
                sender="MonitoringAgent",
                receiver="LeadOrchestrator",
                correlation_id=incident.correlation_id,
                payload_type="IncidentEvent",
                payload=incident.model_dump(mode="json"),
                task_ledger=None,
                progress_ledger=None,
                target_queue=settings.INCIDENT_QUEUE
            )
        return incident

    async def process_incident(self, incident: IncidentEvent) -> Dict[str, Any]:
        """
        Executes Magentic Dual-Loop A2A pipeline via Lead Orchestrator (Manager Agent).
        """
        logger.info(f"MAGENTIC WORKFLOW: Delegating Incident '{incident.incident_id}' to Lead Orchestrator")
        return await self.manager_agent.orchestrate_incident(incident)

    async def handle_human_decision(
        self,
        decision: ApprovalDecisionPayload,
        remediation_type: str,
        parameters: Dict[str, Any],
        root_cause: str
    ) -> Dict[str, Any]:
        """
        Executes Production Remediation and Verification Agent audit after Human Approval via Lead Orchestrator.
        """
        logger.info(f"MAGENTIC WORKFLOW: Delegating Human Decision for Incident '{decision.incident_id}' to Lead Orchestrator")
        return await self.manager_agent.orchestrate_human_decision(
            decision=decision,
            remediation_type=remediation_type,
            parameters=parameters,
            root_cause=root_cause
        )

