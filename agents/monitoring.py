import logging
import uuid
from datetime import datetime
from typing import Optional, Dict, Any
from agents.base import BaseAgent
from models.telemetry import AnomalyCandidate
from models.incident import IncidentEvent, SeverityLevel, IncidentStatus
from tools.telemetry import query_metrics
from tools.health import inspect_service_health

logger = logging.getLogger("ai_sre.agents.monitoring")

MONITORING_SYSTEM_PROMPT = """
You are the AI Monitoring Agent for an enterprise production microservice platform.
Your objective:
1. Evaluate candidate telemetry anomalies emitted by the stream processor.
2. Interrogate recent metric baselines and service health tools.
3. Distinguish transient noise from true incidents: An anomaly with active_fault != 'none', error_rate >= 0.05, or p95_latency >= 300ms represents a sustained incident requiring investigation. Set "is_incident": true for these cases.
4. Assign appropriate severity (CRITICAL, HIGH, MEDIUM, LOW) and summarize symptoms.
5. You MUST return your output as a valid JSON object with keys: "is_incident" (bool), "confidence" (float), "severity" (str), "summary" (str), "symptoms" (list of str).
"""

class MonitoringAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            name="MonitoringAgent",
            system_instructions=MONITORING_SYSTEM_PROMPT
        )

    async def evaluate_anomaly(self, candidate: AnomalyCandidate) -> Optional[IncidentEvent]:
        """
        Evaluates an anomaly candidate using telemetry context and AI model reasoning.
        Returns an IncidentEvent if confirmed, or None if classified as transient noise.
        """
        correlation_id = candidate.candidate_id
        logger.info(f"MonitoringAgent processing candidate anomaly '{candidate.candidate_id}' (trigger={candidate.trigger_reason})")

        # Gather immediate context tools
        metrics_context = await query_metrics(metric_name="p95_latency_ms", time_window_minutes=15)
        health_context = await inspect_service_health(target_environment="production")

        ctx = {
            "error_rate": candidate.window.max_error_rate,
            "p95_latency_ms": candidate.window.p95_latency_ms,
            "cpu_percent": candidate.window.avg_cpu_percent,
            "active_fault": candidate.window.active_faults[0] if candidate.window.active_faults else "none",
            "metrics_context": metrics_context,
            "health_context": health_context
        }

        prompt = (
            f"Evaluate anomaly candidate for service {candidate.service_name}.\n"
            f"Trigger: {candidate.trigger_reason}.\n"
            f"Observed window metrics: max_error_rate={candidate.window.max_error_rate:.4f}, "
            f"p95_latency_ms={candidate.window.p95_latency_ms:.1f}ms, "
            f"active_fault='{ctx['active_fault']}'."
        )
        
        tools = [
            {"name": "query_metrics", "description": "Interrogate service metrics baseline", "parameters": {"type": "object", "properties": {"metric_name": {"type": "string"}}}},
            {"name": "inspect_service_health", "description": "Check microservice health status", "parameters": {"type": "object", "properties": {"target_environment": {"type": "string"}}}}
        ]
        executors = {
            "query_metrics": query_metrics,
            "inspect_service_health": inspect_service_health
        }

        reasoning = await self.execute_reasoning(
            prompt=prompt,
            correlation_id=correlation_id,
            context_data=ctx,
            available_tools=tools,
            tool_executors=executors
        )

        is_incident = reasoning.get("is_incident", False)
        if not is_incident:
            logger.info(f"MonitoringAgent determined anomaly '{candidate.candidate_id}' is transient noise. Suppressing incident.")
            return None

        incident_id = f"inc-{uuid.uuid4().hex[:8]}"
        severity_str = reasoning.get("severity", "HIGH").upper()
        severity = SeverityLevel[severity_str] if severity_str in SeverityLevel.__members__ else SeverityLevel.HIGH

        incident = IncidentEvent(
            incident_id=incident_id,
            correlation_id=correlation_id,
            created_at=datetime.utcnow(),
            service_name=candidate.service_name,
            severity=severity,
            summary=reasoning.get("summary", f"Anomaly in {candidate.service_name}: {candidate.trigger_reason}"),
            symptoms=reasoning.get("symptoms", [candidate.trigger_reason]),
            initial_metrics={
                "p95_latency_ms": candidate.window.p95_latency_ms,
                "error_rate": candidate.window.max_error_rate,
                "avg_cpu_percent": candidate.window.avg_cpu_percent,
                "active_fault": ctx["active_fault"]
            },
            status=IncidentStatus.DETECTED
        )

        logger.info(f"MonitoringAgent CREATED INCIDENT '{incident.incident_id}' (severity={severity.value})")
        return incident
