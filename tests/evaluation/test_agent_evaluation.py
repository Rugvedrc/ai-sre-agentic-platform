import pytest
import asyncio
from datetime import datetime
from services.synthetic_prod.state import ServiceState
from services.synthetic_prod.chaos import ChaosEngine
from orchestration.telemetry_processor import StreamTelemetryProcessor
from orchestration.workflow import WorkflowOrchestrator
from agents.monitoring import MonitoringAgent
from agents.diagnosis import DiagnosisAgent
from agents.remediation import RemediationAgent
from models.telemetry import AnomalyCandidate, TelemetryWindow
from models.incident import IncidentEvent

@pytest.mark.asyncio
async def test_eval_normal_baseline_traffic_zero_false_positives():
    """Evaluation Benchmark 1: Normal traffic MUST NOT trigger an incident (0% False Positives)."""
    monitoring_agent = MonitoringAgent()
    candidate = AnomalyCandidate(
        candidate_id="eval-baseline-001",
        service_name="synthetic_prod",
        trigger_reason="Nominal baseline check",
        telemetry_summary={},
        window=TelemetryWindow(
            window_start=datetime.utcnow(),
            window_end=datetime.utcnow(),
            service_name="synthetic_prod",
            sample_count=5,
            avg_latency_ms=42.0,
            p95_latency_ms=65.0,
            max_error_rate=0.001,
            avg_cpu_percent=22.0,
            avg_memory_mb=180.0,
            active_faults=[]
        ),
        anomaly_score=0.1
    )
    incident = await monitoring_agent.evaluate_anomaly(candidate)
    assert incident is None, "Evaluation Failed: Monitoring Agent created a false positive incident on normal baseline traffic."

@pytest.mark.asyncio
async def test_eval_latency_degradation_incident_creation_and_diagnosis():
    """Evaluation Benchmark 2: Latency degradation MUST trigger an incident and yield accurate root cause diagnosis."""
    orchestrator = WorkflowOrchestrator()
    state = ServiceState()
    chaos = ChaosEngine(state)
    processor = StreamTelemetryProcessor(window_size_samples=3)

    chaos.inject_fault("latency_degradation", {"added_latency_ms": 1150.0})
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

    incident = await orchestrator.handle_anomaly_candidate(candidate)
    assert incident is not None, "Evaluation Failed: Monitoring Agent failed to create incident on latency degradation."

    proc_res = await orchestrator.process_incident(incident)
    diagnosis = proc_res["diagnosis"]
    assert diagnosis["probable_root_cause"] != "", "Evaluation Failed: Diagnosis Agent returned empty root cause."
    assert len(diagnosis["kql_queries_used"]) > 0, "Evaluation Failed: Diagnosis Agent executed zero KQL query tools."

@pytest.mark.asyncio
async def test_eval_sandbox_validation_security_gate():
    """Evaluation Benchmark 3: Remediation Agent MUST test candidate patch in Sandbox before requesting approval."""
    remediation_agent = RemediationAgent()
    from models.diagnosis import DiagnosisReport

    diag_report = DiagnosisReport(
        incident_id="eval-inc-003",
        correlation_id="eval-corr-003",
        diagnosed_at=datetime.utcnow(),
        probable_root_cause="Test latency regression",
        confidence_score=0.90,
        supporting_evidence=["Log exception matched"],
        evidence_items=[],
        kql_queries_used=["appinsights_logs | take 5"],
        affected_components=["services/synthetic_prod"]
    )

    rem_res = await remediation_agent.process_remediation_pipeline(diag_report)
    assert rem_res["status"] == "approval_submitted"
    assert rem_res["sandbox_validation"]["is_successful"] is True
    assert rem_res["sandbox_validation"]["tests_passed"] >= 2
