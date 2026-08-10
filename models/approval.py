from pydantic import BaseModel, Field
from datetime import datetime
from enum import Enum
from typing import Dict, Any, List, Optional
from models.incident import SeverityLevel
from models.remediation import SandboxValidationResult

class ApprovalStatus(str, Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"

class ApprovalRequestPayload(BaseModel):
    approval_id: str
    incident_id: str
    correlation_id: str
    submitted_at: datetime = Field(default_factory=datetime.utcnow)
    severity: SeverityLevel
    symptoms: List[str]
    root_cause_summary: str
    confidence: float
    evidence: List[str]
    proposed_remediation: Dict[str, Any]
    why_remediation_should_work: str
    sandbox_changes: Dict[str, Any]
    sandbox_validation: SandboxValidationResult
    risk_assessment: str
    expected_prod_impact: str
    rollback_information: str
    status: ApprovalStatus = ApprovalStatus.PENDING
    expires_at: datetime

class ApprovalDecisionPayload(BaseModel):
    approval_id: str
    incident_id: str
    decided_at: datetime = Field(default_factory=datetime.utcnow)
    approver: str = "human_operator"
    approved: bool
    comments: Optional[str] = None
    approval_token: Optional[str] = None
