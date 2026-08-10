from pydantic import BaseModel, Field
from datetime import datetime
from enum import Enum
from typing import Dict, Any, List, Optional

class SeverityLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"

class IncidentStatus(str, Enum):
    DETECTED = "DETECTED"
    INVESTIGATING = "INVESTIGATING"
    DIAGNOSED = "DIAGNOSED"
    SANDBOX_TESTING = "SANDBOX_TESTING"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    REMEDIATING = "REMEDIATING"
    VERIFYING = "VERIFYING"
    CLOSED = "CLOSED"
    FAILED = "FAILED"
    ESCALATED = "ESCALATED"

class IncidentEvent(BaseModel):
    incident_id: str
    correlation_id: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    service_name: str = "synthetic_prod"
    severity: SeverityLevel
    summary: str
    symptoms: List[str]
    initial_metrics: Dict[str, Any]
    status: IncidentStatus = IncidentStatus.DETECTED

class IncidentResolutionReport(BaseModel):
    incident_id: str
    resolved_at: datetime = Field(default_factory=datetime.utcnow)
    final_status: IncidentStatus
    root_cause_summary: str
    remediation_type: str
    post_verification_successful: bool
    recovery_time_seconds: float
    audit_summary: List[str]
