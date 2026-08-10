from pydantic import BaseModel, Field
from datetime import datetime
from typing import Dict, Any, List, Optional
from enum import Enum

class Environment(str, Enum):
    PRODUCTION = "production"
    SANDBOX = "sandbox"

class TelemetryEvent(BaseModel):
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    service_name: str = Field(default="synthetic_prod")
    environment: Environment = Field(default=Environment.PRODUCTION)
    request_count: int = Field(default=1)
    latency_ms: float = Field(default=45.0)
    error_rate: float = Field(default=0.0)
    cpu_percent: float = Field(default=20.0)
    memory_mb: float = Field(default=150.0)
    dependency_latency_ms: float = Field(default=15.0)
    dependency_error_rate: float = Field(default=0.0)
    active_fault: str = Field(default="none")
    config_version: str = Field(default="v1.0.0")
    correlation_id: str = Field(default="")

class TelemetryWindow(BaseModel):
    window_start: datetime
    window_end: datetime
    service_name: str
    sample_count: int
    avg_latency_ms: float
    p95_latency_ms: float
    max_error_rate: float
    avg_cpu_percent: float
    avg_memory_mb: float
    active_faults: List[str]

class AnomalyCandidate(BaseModel):
    candidate_id: str
    detected_at: datetime = Field(default_factory=datetime.utcnow)
    service_name: str
    anomaly_score: float
    trigger_reason: str
    telemetry_summary: Dict[str, Any]
    window: TelemetryWindow
