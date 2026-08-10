import logging
import uuid
from datetime import datetime
from typing import List, Dict, Any, Optional
from models.telemetry import TelemetryEvent, TelemetryWindow, AnomalyCandidate

logger = logging.getLogger("ai_sre.orchestration.telemetry_processor")

class StreamTelemetryProcessor:
    """
    Stream Processor for Event Hubs telemetry stream.
    Aggregates metrics over time windows and identifies candidate anomalies.
    Separates high-volume telemetry processing from LLM Agent reasoning.
    """
    def __init__(self, window_size_samples: int = 5):
        self.window_size = window_size_samples
        self._event_buffer: List[TelemetryEvent] = []

    def process_telemetry_batch(self, events: List[Dict[str, Any]]) -> Optional[AnomalyCandidate]:
        """
        Ingests a batch of raw telemetry event dicts from Event Hubs.
        Returns an AnomalyCandidate if candidate thresholds are breached.
        """
        for evt_dict in events:
            try:
                evt = TelemetryEvent(**evt_dict)
                self._event_buffer.append(evt)
            except Exception as e:
                logger.warning(f"Malformed telemetry event skipped: {e}")

        if len(self._event_buffer) < self.window_size:
            return None

        # Process sliding window
        window_events = self._event_buffer[-self.window_size:]
        self._event_buffer = self._event_buffer[-self.window_size:]  # keep recent

        sample_count = len(window_events)
        avg_latency = sum(e.latency_ms for e in window_events) / sample_count
        p95_latency = max(e.latency_ms for e in window_events)
        max_error_rate = max(e.error_rate for e in window_events)
        avg_cpu = sum(e.cpu_percent for e in window_events) / sample_count
        avg_memory = sum(e.memory_mb for e in window_events) / sample_count
        active_faults = list(set(e.active_fault for e in window_events if e.active_fault != "none"))

        window = TelemetryWindow(
            window_start=window_events[0].timestamp,
            window_end=window_events[-1].timestamp,
            service_name=window_events[0].service_name,
            sample_count=sample_count,
            avg_latency_ms=round(avg_latency, 2),
            p95_latency_ms=round(p95_latency, 2),
            max_error_rate=round(max_error_rate, 4),
            avg_cpu_percent=round(avg_cpu, 2),
            avg_memory_mb=round(avg_memory, 2),
            active_faults=active_faults
        )

        # Check candidate triggers
        reasons = []
        score = 0.0

        if max_error_rate >= 0.05:
            reasons.append(f"Elevated error rate ({max_error_rate:.2f} >= 0.05)")
            score += 0.5
        if p95_latency >= 300.0:
            reasons.append(f"High p95 latency ({p95_latency:.1f}ms >= 300ms)")
            score += 0.4
        if avg_cpu >= 85.0:
            reasons.append(f"High CPU utilization ({avg_cpu:.1f}% >= 85%)")
            score += 0.3
        if active_faults:
            reasons.append(f"Active fault detected in metrics stream: {active_faults}")
            score += 0.8

        if score >= 0.4:
            trigger_reason = "; ".join(reasons)
            candidate = AnomalyCandidate(
                candidate_id=f"anom-{uuid.uuid4().hex[:8]}",
                detected_at=datetime.utcnow(),
                service_name=window.service_name,
                anomaly_score=min(score, 1.0),
                trigger_reason=trigger_reason,
                telemetry_summary={
                    "p95_latency_ms": p95_latency,
                    "max_error_rate": max_error_rate,
                    "avg_cpu_percent": avg_cpu,
                    "active_faults": active_faults
                },
                window=window
            )
            logger.warning(f"STREAM PROCESSOR: Candidate Anomaly Detected! (score={score:.2f}, reason={trigger_reason})")
            return candidate

        return None
