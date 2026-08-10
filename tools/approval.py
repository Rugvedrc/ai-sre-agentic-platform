import logging
import uuid
from datetime import datetime, timedelta
from typing import Dict, Any, List
from config.settings import settings
from azure_services.service_bus import ServiceBusClient
from models.approval import ApprovalRequestPayload, ApprovalStatus
from models.remediation import SandboxValidationResult
from models.incident import SeverityLevel

logger = logging.getLogger("ai_sre.tools.approval")
_service_bus = ServiceBusClient()

async def submit_approval_request(
    incident_id: str,
    correlation_id: str,
    severity: SeverityLevel,
    symptoms: List[str],
    root_cause_summary: str,
    confidence: float,
    evidence: List[str],
    proposed_remediation: Dict[str, Any],
    why_remediation_should_work: str,
    sandbox_changes: Dict[str, Any],
    sandbox_validation: SandboxValidationResult,
    risk_assessment: str,
    expected_prod_impact: str,
    rollback_information: str
) -> Dict[str, Any]:
    """
    Submits structured approval request payload to Azure Service Bus approvals queue.
    Human operator must explicitly approve before any production remediation can execute.
    """
    approval_id = f"appr-{uuid.uuid4().hex[:8]}"
    expires_at = datetime.utcnow() + timedelta(seconds=settings.HUMAN_APPROVAL_TIMEOUT_SECONDS)

    payload = ApprovalRequestPayload(
        approval_id=approval_id,
        incident_id=incident_id,
        correlation_id=correlation_id,
        submitted_at=datetime.utcnow(),
        severity=severity,
        symptoms=symptoms,
        root_cause_summary=root_cause_summary,
        confidence=confidence,
        evidence=evidence,
        proposed_remediation=proposed_remediation,
        why_remediation_should_work=why_remediation_should_work,
        sandbox_changes=sandbox_changes,
        sandbox_validation=sandbox_validation,
        risk_assessment=risk_assessment,
        expected_prod_impact=expected_prod_impact,
        rollback_information=rollback_information,
        status=ApprovalStatus.PENDING,
        expires_at=expires_at
    )

    logger.info(f"TOOL_CALL [submit_approval_request]: approval_id={approval_id}, incident_id={incident_id}")
    
    # Register request in approval manager state
    from services.control_plane.approval_manager import approval_manager
    approval_manager.register_request(payload)

    # Trigger Discord notification for new approval request
    from telemetry.discord_notifier import discord_notifier
    try:
        await discord_notifier.notify_approval_requested(payload)
    except Exception as ex:
        logger.warning(f"Discord notification dispatch warning: {ex}")

    await _service_bus.send_message(
        queue_name=settings.APPROVAL_QUEUE,
        payload=payload.model_dump(mode="json"),
        correlation_id=correlation_id
    )

    return {
        "status": "submitted",
        "approval_id": approval_id,
        "incident_id": incident_id,
        "expires_at": expires_at.isoformat()
    }
