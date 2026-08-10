import pytest
from datetime import datetime
from orchestration.telemetry_processor import StreamTelemetryProcessor
from models.telemetry import Environment

def test_stream_processor_anomaly_detection():
    processor = StreamTelemetryProcessor(window_size_samples=3)

    # Clean events batch
    clean_batch = [
        {
            "timestamp": datetime.utcnow().isoformat(),
            "service_name": "synthetic_prod",
            "environment": "production",
            "latency_ms": 40.0,
            "error_rate": 0.001,
            "cpu_percent": 20.0,
            "memory_mb": 150.0,
            "active_fault": "none"
        }
        for _ in range(3)
    ]
    candidate_clean = processor.process_telemetry_batch(clean_batch)
    assert candidate_clean is None

    # Anomaly batch with error spike
    abnormal_batch = [
        {
            "timestamp": datetime.utcnow().isoformat(),
            "service_name": "synthetic_prod",
            "environment": "production",
            "latency_ms": 450.0,
            "error_rate": 0.35,
            "cpu_percent": 75.0,
            "active_fault": "error_spike"
        }
        for _ in range(3)
    ]
    candidate = processor.process_telemetry_batch(abnormal_batch)
    assert candidate is not None
    assert candidate.anomaly_score >= 0.5
    assert "error_spike" in candidate.trigger_reason or "Elevated error rate" in candidate.trigger_reason
