import pytest
from datetime import datetime
from models.a2a import (
    A2AMessage,
    A2AMessageType,
    TaskLedger,
    ProgressLedger,
    ProgressEntry,
    SubtaskStatus,
    IncidentPlanStatus
)
from models.incident import IncidentEvent, SeverityLevel
from agents.manager import MagenticManagerAgent

@pytest.mark.asyncio
async def test_magentic_ledgers_initialization():
    manager = MagenticManagerAgent()
    incident = IncidentEvent(
        incident_id="inc-mag-01",
        correlation_id="corr-mag-01",
        severity=SeverityLevel.HIGH,
        summary="Synthetic latency spike detected",
        symptoms=["Latency exceeds 1000ms"],
        initial_metrics={"latency_ms": 1200.0}
    )

    task_ledger, progress_ledger = manager.create_initial_ledgers(incident)
    assert task_ledger.incident_id == "inc-mag-01"
    assert task_ledger.status == IncidentPlanStatus.PLANNING
    assert len(task_ledger.plan_steps) == 5
    assert len(task_ledger.facts) == 3
    assert progress_ledger.stall_count == 0
    assert progress_ledger.max_stalls == 3

@pytest.mark.asyncio
async def test_magentic_stall_detection_and_replanning():
    manager = MagenticManagerAgent()
    task_ledger = TaskLedger(
        incident_id="inc-mag-02",
        facts=["Fact 1"],
        hypotheses=["Hypothesis 1"],
        plan_steps=["Step 1", "Step 2"],
        current_step_index=0
    )
    progress_ledger = ProgressLedger(incident_id="inc-mag-02", entries=[])

    failed_entry = ProgressEntry(
        subtask_id="subtask-failed-1",
        step_description="Subtask that failed",
        assigned_agent="DiagnosisAgent",
        status=SubtaskStatus.FAILED
    )

    # 1st stall
    is_stalled = manager.detect_and_handle_stall(task_ledger, progress_ledger, failed_entry)
    assert not is_stalled
    assert progress_ledger.stall_count == 1

    # 2nd stall
    is_stalled = manager.detect_and_handle_stall(task_ledger, progress_ledger, failed_entry)
    assert not is_stalled
    assert progress_ledger.stall_count == 2

    # 3rd stall triggers outer loop re-planning
    is_stalled = manager.detect_and_handle_stall(task_ledger, progress_ledger, failed_entry)
    assert is_stalled
    assert task_ledger.replanned_count == 1
    assert progress_ledger.stall_count == 0
    assert "Fallback Step 1" in task_ledger.plan_steps[0]

@pytest.mark.asyncio
async def test_magentic_manager_orchestration_loop():
    manager = MagenticManagerAgent()
    incident = IncidentEvent(
        incident_id="inc-mag-03",
        correlation_id="corr-mag-03",
        severity=SeverityLevel.HIGH,
        summary="High error rate spike",
        symptoms=["HTTP 500 exceptions"],
        initial_metrics={"active_fault": "error_spike"}
    )

    result = await manager.orchestrate_incident(incident)
    assert result["incident_id"] == "inc-mag-03"
    assert "task_ledger" in result
    assert "progress_ledger" in result
    assert result["task_ledger"]["status"] == IncidentPlanStatus.AWAITING_APPROVAL.value
    assert len(result["progress_ledger"]["entries"]) >= 2
