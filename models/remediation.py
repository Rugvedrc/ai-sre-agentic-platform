from pydantic import BaseModel, Field
from datetime import datetime
from enum import Enum
from typing import Dict, Any, List, Optional

class RemediationStatus(str, Enum):
    PROPOSED = "PROPOSED"
    SANDBOX_TESTING = "SANDBOX_TESTING"
    SANDBOX_PASSED = "SANDBOX_PASSED"
    SANDBOX_FAILED = "SANDBOX_FAILED"
    APPLYING_PROD = "APPLYING_PROD"
    PROD_SUCCESS = "PROD_SUCCESS"
    PROD_FAILED = "PROD_FAILED"

class RemediationPlan(BaseModel):
    plan_id: str
    incident_id: str
    remediation_type: str
    parameters: Dict[str, Any]
    explanation: str
    risk_assessment: str
    expected_prod_impact: str
    status: RemediationStatus = RemediationStatus.PROPOSED

class SandboxValidationResult(BaseModel):
    sandbox_id: str
    remediation_type: str
    parameters: Dict[str, Any]
    tests_passed: int
    tests_failed: int
    validation_logs: List[str]
    is_successful: bool
    executed_at: datetime = Field(default_factory=datetime.utcnow)

class ProductionRemediationResult(BaseModel):
    incident_id: str
    approval_token: str
    remediation_type: str
    parameters: Dict[str, Any]
    applied_at: datetime = Field(default_factory=datetime.utcnow)
    status: RemediationStatus
    details: str
