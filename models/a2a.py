from datetime import datetime
from typing import Dict, Any, List, Optional
from enum import Enum
from pydantic import BaseModel, Field

class A2AMessageType(str, Enum):
    TASK_ASSIGNMENT = "TASK_ASSIGNMENT"
    TASK_RESULT = "TASK_RESULT"
    TASK_FEEDBACK = "TASK_FEEDBACK"
    PLAN_UPDATE = "PLAN_UPDATE"
    APPROVAL_REQUEST = "APPROVAL_REQUEST"
    RESOLUTION_NOTIFICATION = "RESOLUTION_NOTIFICATION"

class LedgerStatus(str, Enum):
    PLANNING = "PLANNING"
    INVESTIGATING = "INVESTIGATING"
    SANDBOX_TESTING = "SANDBOX_TESTING"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    PROD_EXECUTING = "PROD_EXECUTING"
    VERIFYING = "VERIFYING"
    RESOLVED = "RESOLVED"
    FAILED = "FAILED"

class TaskLedger(BaseModel):
    """
    Outer Loop Task Ledger: Tracks high-level facts, hypotheses, master plan steps, and global incident status.
    """
    incident_id: str
    status: LedgerStatus = Field(default=LedgerStatus.PLANNING)
    facts: List[str] = Field(default_factory=list, description="Empirically confirmed findings")
    hypotheses: List[str] = Field(default_factory=list, description="Active diagnostic theories")
    plan_steps: List[str] = Field(default_factory=list, description="Ordered master plan execution steps")
    current_step_index: int = Field(default=0)
    replanned_count: int = Field(default=0)

class ProgressLedgerEntry(BaseModel):
    """
    Individual entry in the Inner Loop Progress Ledger recording agent action, result, and reflection notes.
    """
    entry_id: str = Field(default_factory=lambda: f"prog-{datetime.utcnow().timestamp()}")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    step_name: str = Field(default="Subtask Execution")
    assigned_agent: str = Field(default="SubordinateAgent")
    action: str = Field(default="Execute Subtask")
    status: str = Field(default="SUCCESS", description="SUCCESS, FAILED, STALLED, RETRYING")
    result_summary: str = Field(default="Subtask finished")
    reflection_notes: str = Field(default="")
    subtask_id: str = Field(default="")
    step_description: str = Field(default="")

# Type aliases for backwards compatibility
ProgressEntry = ProgressLedgerEntry
IncidentPlanStatus = LedgerStatus

class SubtaskStatus(str, Enum):
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    STALLED = "STALLED"
    RETRYING = "RETRYING"

class ProgressLedger(BaseModel):
    """
    Inner Loop Progress Ledger: Tracks subtask progress, reflection notes, and stall detection.
    """
    incident_id: str
    stall_count: int = Field(default=0, description="Consecutive subtask failure count")
    max_stalls: int = Field(default=3, description="Stall threshold triggering Outer Loop re-planning")
    entries: List[ProgressLedgerEntry] = Field(default_factory=list, description="Historical log of executed subtasks")

class A2AMessage(BaseModel):
    """
    Standardized Agent-to-Agent (A2A) Message Envelope for Magentic multi-agent architecture.
    """
    message_id: str = Field(description="Unique message identifier")
    sender_agent: str = Field(description="Name of the sending agent")
    receiver_agent: str = Field(description="Name of the receiving agent")
    correlation_id: str = Field(description="Tracking correlation identifier across the incident lifecycle")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="UTC timestamp of dispatch")
    message_type: A2AMessageType = Field(default=A2AMessageType.TASK_ASSIGNMENT, description="Type of A2A message")
    payload_type: str = Field(description="Schema type of the message payload")
    payload: Dict[str, Any] = Field(description="Structured message payload content")
    task_ledger: Optional[TaskLedger] = Field(default=None, description="Snapshot of Outer Loop Task Ledger")
    progress_ledger: Optional[ProgressLedger] = Field(default=None, description="Snapshot of Inner Loop Progress Ledger")
    target_queue: Optional[str] = Field(default=None, description="Service Bus queue name for message delivery")
    execution_status: Optional[str] = Field(default="PENDING", description="Status of A2A task processing: PENDING, COMPLETED, FAILED")

