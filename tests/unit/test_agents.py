import pytest
from datetime import datetime
from models.telemetry import AnomalyCandidate, TelemetryWindow
from models.incident import IncidentEvent, SeverityLevel, IncidentStatus
from models.diagnosis import DiagnosisReport
from agents.monitoring import MonitoringAgent
from agents.diagnosis import DiagnosisAgent
from agents.remediation import RemediationAgent
from agents.verification import VerificationAgent

@pytest.mark.asyncio
async def test_monitoring_agent_anomaly_evaluation():
    agent = MonitoringAgent()
    window = TelemetryWindow(
        window_start=datetime.utcnow(),
        window_end=datetime.utcnow(),
        service_name="synthetic_prod",
        sample_count=5,
        avg_latency_ms=1250.0,
        p95_latency_ms=1500.0,
        max_error_rate=0.45,
        avg_cpu_percent=60.0,
        avg_memory_mb=180.0,
        active_faults=["latency_degradation"]
    )
    candidate = AnomalyCandidate(
        candidate_id="anom-test-01",
        detected_at=datetime.utcnow(),
        service_name="synthetic_prod",
        anomaly_score=0.9,
        trigger_reason="Elevated error rate and latency spike",
        telemetry_summary={},
        window=window
    )

    incident = await agent.evaluate_anomaly(candidate)
    assert incident is not None
    assert isinstance(incident, IncidentEvent)
    assert incident.service_name == "synthetic_prod"
    assert incident.status == IncidentStatus.DETECTED

@pytest.mark.asyncio
async def test_diagnosis_agent():
    agent = DiagnosisAgent()
    incident = IncidentEvent(
        incident_id="inc-test-01",
        correlation_id="corr-test-01",
        severity=SeverityLevel.HIGH,
        summary="High error rate detected",
        symptoms=["HTTP 500 spike"],
        initial_metrics={"active_fault": "error_spike"}
    )

    report = await agent.diagnose_incident(incident)
    assert isinstance(report, DiagnosisReport)
    assert report.incident_id == "inc-test-01"
    assert report.confidence_score >= 0.70

@pytest.mark.asyncio
async def test_remediation_agent_sandbox_pipeline():
    agent = RemediationAgent()
    diagnosis = DiagnosisReport(
        incident_id="inc-test-02",
        correlation_id="corr-test-02",
        diagnosed_at=datetime.utcnow(),
        probable_root_cause="Configuration parameter corruption",
        confidence_score=0.90,
        supporting_evidence=["Exception match in log analytics"],
        kql_queries_used=[],
        affected_components=["services/synthetic_prod"]
    )

    res = await agent.process_remediation_pipeline(diagnosis, severity=SeverityLevel.HIGH)
    assert res["status"] == "approval_submitted"
    assert "approval_id" in res
    assert res["sandbox_validation"]["is_successful"] is True

@pytest.mark.asyncio
async def test_verification_agent():
    agent = VerificationAgent()
    report = await agent.verify_incident_recovery(
        incident_id="inc-test-03",
        correlation_id="corr-test-03",
        remediation_type="restore_known_good_config",
        root_cause="Config corruption",
        observation_duration_seconds=1
    )
    assert report.incident_id == "inc-test-03"
    assert report.final_status in [IncidentStatus.CLOSED, IncidentStatus.ESCALATED]

@pytest.mark.asyncio
async def test_magentic_manager_dual_loop():
    from agents.manager import MagenticManagerAgent
    manager = MagenticManagerAgent()

    incident = IncidentEvent(
        incident_id="inc-mag-01",
        correlation_id="corr-mag-01",
        severity=SeverityLevel.HIGH,
        summary="Magentic test incident",
        symptoms=["Latency spike"],
        initial_metrics={"active_fault": "latency_degradation"}
    )

    task_ledger, progress_ledger = manager.initialize_ledgers(incident)
    assert len(task_ledger.plan_steps) == 5
    assert progress_ledger.stall_count == 0

    # Simulate subtask failures to trigger Outer Loop stall recovery
    progress_ledger.stall_count = 3
    task_ledger, progress_ledger, dec = await manager.evaluate_next_step(
        task_ledger,
        progress_ledger,
        latest_result={"agent_name": "DiagnosisAgent", "step_name": "Step 1", "status": "FAILED", "summary": "Failed subtask"}
    )

    assert progress_ledger.stall_count == 0  # Reset after re-planning
    assert any("Fallback Step" in step for step in task_ledger.plan_steps)

