import logging
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from models.approval import ApprovalRequestPayload, ApprovalDecisionPayload, ApprovalStatus
from services.control_plane.approval_manager import approval_manager

logger = logging.getLogger("ai_sre.control_plane.routes")
router = APIRouter(prefix="/approvals", tags=["Human Approval Gate"])

class DecisionRequest(BaseModel):
    approver: str = "human_operator"
    comments: Optional[str] = "Approved after reviewing empirical sandbox validation proof."

@router.get("", response_model=List[ApprovalRequestPayload])
async def list_approval_requests(status: Optional[ApprovalStatus] = None):
    return approval_manager.list_requests(status_filter=status)

@router.get("/{approval_id}", response_model=ApprovalRequestPayload)
async def get_approval_request_detail(approval_id: str):
    req = approval_manager.get_request(approval_id)
    if not req:
        raise HTTPException(status_code=404, detail=f"Approval ID '{approval_id}' not found.")
    return req

@router.post("/{approval_id}/approve", response_model=ApprovalDecisionPayload)
async def approve_remediation(approval_id: str, body: DecisionRequest):
    try:
        decision = approval_manager.process_decision(
            approval_id=approval_id,
            approved=True,
            approver=body.approver,
            comments=body.comments
        )
        return decision
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/{approval_id}/reject", response_model=ApprovalDecisionPayload)
async def reject_remediation(approval_id: str, body: DecisionRequest):
    try:
        decision = approval_manager.process_decision(
            approval_id=approval_id,
            approved=False,
            approver=body.approver,
            comments=body.comments
        )
        return decision
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
