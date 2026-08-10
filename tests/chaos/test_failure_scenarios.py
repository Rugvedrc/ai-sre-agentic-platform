import pytest
import asyncio
from datetime import datetime
from services.synthetic_prod.state import ServiceState
from services.synthetic_prod.chaos import ChaosEngine
from orchestration.telemetry_processor import StreamTelemetryProcessor
from orchestration.workflow import WorkflowOrchestrator
from services.control_plane.approval_manager import approval_manager
from models.approval import ApprovalStatus
from models.incident import IncidentStatus

@pytest.mark.asyncio
async def test_e2e_incident_lifecycle_approval_and_recovery():
    # 1. Setup production state & chaos engine
    state = ServiceState()
    chaos = ChaosEngine(state)
    orchestrator = WorkflowOrchestrator()
    processor = StreamTelemetryProcessor(window_size_samples=3)

    # 2. Inject failure scenario into Production
    chaos.inject_fault("latency_degradation", {"added_latency_ms": 1100.0})

    # 3. Telemetry Stream Processor detects candidate anomaly
    metrics = state.get_metrics()
    batch = [{
        "timestamp": datetime.utcnow().isoformat(),
        "service_name": "synthetic_prod",
        "environment": "production",
        "latency_ms": metrics["latency_ms"],
        "error_rate": metrics["error_rate"],
        "cpu_percent": metrics["cpu_percent"],
        "memory_mb": metrics["memory_mb"],
        "active_fault": metrics["active_fault"]
    } for _ in range(3)]
    
    candidate = processor.process_telemetry_batch(batch)
    assert candidate is not None

    # 4. Monitoring Agent evaluates anomaly & creates incident
    incident = await orchestrator.handle_anomaly_candidate(candidate)
    assert incident is not None
    assert incident.status == IncidentStatus.DETECTED

    # 5. Diagnosis & Remediation Agents process incident -> Sandbox testing -> Submit Approval
    proc_res = await orchestrator.process_incident(incident)
    assert proc_res["remediation_result"]["status"] == "approval_submitted"
    approval_id = proc_res["remediation_result"]["approval_id"]

    # 6. Verify Human Approval request registered in Control Plane
    appr_req = approval_manager.get_request(approval_id)
    assert appr_req is not None
    assert appr_req.status == ApprovalStatus.PENDING

    # 7. Human Operator approves remediation
    decision = approval_manager.process_decision(
        approval_id=approval_id,
        approved=True,
        approver="senior_sre_operator",
        comments="Approved sandbox-validated fix."
    )
    assert decision.approved is True
    assert decision.approval_token is not None

    # Clear chaos in state so verification sees recovery
    chaos.clear_fault()

    # 8. Execute Production Remediation and Post-Verification
    final_res = await orchestrator.handle_human_decision(
        decision=decision,
        remediation_type="restore_known_good_config",
        parameters={"target_version": "v1.0.0"},
        root_cause=proc_res["diagnosis"]["probable_root_cause"]
    )

    assert final_res["status"] == "completed"
    assert final_res["resolution_report"]["final_status"] == IncidentStatus.CLOSED.value
    assert final_res["resolution_report"]["post_verification_successful"] is True


@pytest.mark.asyncio
async def test_e2e_incident_rejection():
    # Setup state & orchestrator
    state = ServiceState()
    chaos = ChaosEngine(state)
    orchestrator = WorkflowOrchestrator()
    processor = StreamTelemetryProcessor(window_size_samples=3)

    chaos.inject_fault("error_spike", {"error_rate": 0.50})
    metrics = state.get_metrics()
    
    batch = [{
        "timestamp": datetime.utcnow().isoformat(),
        "service_name": "synthetic_prod",
        "environment": "production",
        "latency_ms": metrics["latency_ms"],
        "error_rate": metrics["error_rate"],
        "cpu_percent": metrics["cpu_percent"],
        "memory_mb": metrics["memory_mb"],
        "active_fault": metrics["active_fault"]
    } for _ in range(3)]

    candidate = processor.process_telemetry_batch(batch)
    incident = await orchestrator.handle_anomaly_candidate(candidate)
    proc_res = await orchestrator.process_incident(incident)
    
    approval_id = proc_res["remediation_result"]["approval_id"]

    # Human REJECTS remediation
    decision = approval_manager.process_decision(
        approval_id=approval_id,
        approved=False,
        approver="duty_manager",
        comments="Rejecting proposed fix due to ongoing maintenance window."
    )
    assert decision.approved is False
    assert decision.approval_token is None

    final_res = await orchestrator.handle_human_decision(
        decision=decision,
        remediation_type="restore_known_good_config",
        parameters={"target_version": "v1.0.0"},
        root_cause=proc_res["diagnosis"]["probable_root_cause"]
    )

    assert final_res["status"] == "rejected"
    # Verify production remained in error state
    assert state.active_fault == "error_spike"
