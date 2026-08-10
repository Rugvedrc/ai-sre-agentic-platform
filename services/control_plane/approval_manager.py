import logging
import uuid
from datetime import datetime
from typing import Dict, List, Optional
from models.approval import ApprovalRequestPayload, ApprovalDecisionPayload, ApprovalStatus

logger = logging.getLogger("ai_sre.control_plane.approval_manager")

class ApprovalManager:
    """
    State manager for human approval requests.
    Enforces server-side approval validation, single-use token issuance, and expiration limits.
    """
    def __init__(self):
        self._requests: Dict[str, ApprovalRequestPayload] = {}
        self._decisions: Dict[str, ApprovalDecisionPayload] = {}

    def register_request(self, payload: ApprovalRequestPayload) -> None:
        self._requests[payload.approval_id] = payload
        from azure_services.storage import persistent_state_store
        persistent_state_store.save_approval_request(payload)
        logger.info(f"Registered new pending approval request '{payload.approval_id}' for incident '{payload.incident_id}'")

    def list_requests(self, status_filter: Optional[ApprovalStatus] = None) -> List[ApprovalRequestPayload]:
        now = datetime.utcnow()
        results = []
        for req in self._requests.values():
            if req.status == ApprovalStatus.PENDING and now > req.expires_at:
                req.status = ApprovalStatus.EXPIRED
            if status_filter is None or req.status == status_filter:
                results.append(req)
        return results

    def get_request(self, approval_id: str) -> Optional[ApprovalRequestPayload]:
        from azure_services.storage import persistent_state_store
        req = self._requests.get(approval_id) or persistent_state_store.get_approval_request(approval_id)
        if req and req.status == ApprovalStatus.PENDING and datetime.utcnow() > req.expires_at:
            req.status = ApprovalStatus.EXPIRED
        return req

    def process_decision(
        self,
        approval_id: str,
        approved: bool,
        approver: str = "human_operator",
        comments: Optional[str] = None
    ) -> ApprovalDecisionPayload:
        req = self.get_request(approval_id)
        if not req:
            raise KeyError(f"Approval request '{approval_id}' not found.")

        if req.status != ApprovalStatus.PENDING:
            raise ValueError(f"Approval request '{approval_id}' is not pending (current status: {req.status}).")

        token = None
        if approved:
            req.status = ApprovalStatus.APPROVED
            token = f"appr-token-{uuid.uuid4().hex}"
        else:
            req.status = ApprovalStatus.REJECTED

        decision = ApprovalDecisionPayload(
            approval_id=approval_id,
            incident_id=req.incident_id,
            decided_at=datetime.utcnow(),
            approver=approver,
            approved=approved,
            comments=comments,
            approval_token=token
        )

        self._decisions[approval_id] = decision
        from azure_services.storage import persistent_state_store
        persistent_state_store.save_approval_decision(decision)
        persistent_state_store.save_approval_request(req)
        logger.info(f"Human Decision Processed for '{approval_id}': Approved={approved}, TokenIssued={bool(token)}")

        # Async dispatch for Discord decision alert
        try:
            import asyncio
            from telemetry.discord_notifier import discord_notifier
            asyncio.create_task(discord_notifier.notify_approval_decision(decision))
        except Exception as e:
            logger.warning(f"Failed to dispatch Discord decision notification: {e}")

        return decision

approval_manager = ApprovalManager()
