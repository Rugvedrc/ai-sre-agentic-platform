import time
import random
from typing import Dict, Any
from models.telemetry import Environment

class ServiceState:
    def __init__(self, environment: Environment = Environment.PRODUCTION):
        self.environment = environment
        self.active_fault: str = "none"
        self.fault_parameters: Dict[str, Any] = {}
        self.config_version: str = "v1.0.0"
        self.circuit_breaker_open: bool = False
        self.cache_size_items: int = 120
        self.total_requests: int = 0
        self.start_time: float = time.time()

    def get_metrics(self) -> Dict[str, Any]:
        self.total_requests += 1
        
        # Base healthy metrics
        base_latency = random.uniform(35.0, 55.0)
        base_error_rate = 0.001
        base_cpu = random.uniform(15.0, 25.0)
        base_memory = 140.0 + (self.cache_size_items * 0.1)
        base_dep_latency = random.uniform(10.0, 20.0)
        base_dep_errors = 0.0

        # Apply active failure impacts
        if self.active_fault == "latency_degradation":
            added_lat = float(self.fault_parameters.get("added_latency_ms", 1200.0))
            base_latency += added_lat
            base_dep_latency += added_lat * 0.5
            base_cpu += random.uniform(20.0, 35.0)
        elif self.active_fault == "error_spike":
            base_error_rate = float(self.fault_parameters.get("error_rate", 0.45))
        elif self.active_fault == "memory_leak":
            self.cache_size_items += 500  # Rapid cache accumulation
            base_memory = 140.0 + (self.cache_size_items * 0.5)
            if base_memory > 1000.0:
                base_error_rate = 0.60  # Out of memory errors
        elif self.active_fault == "dependency_failure":
            if not self.circuit_breaker_open:
                base_dep_errors = 0.95
                base_error_rate = 0.40
                base_dep_latency = 1500.0
            else:
                base_dep_errors = 0.0
                base_error_rate = 0.01  # Fallback responses served cleanly
        elif self.active_fault == "resource_exhaustion":
            base_cpu = float(self.fault_parameters.get("target_cpu_percent", 95.0))
            base_latency += 800.0

        return {
            "timestamp": time.time(),
            "environment": self.environment.value,
            "config_version": self.config_version,
            "active_fault": self.active_fault,
            "circuit_breaker_open": self.circuit_breaker_open,
            "cache_size_items": self.cache_size_items,
            "total_requests": self.total_requests,
            "latency_ms": round(base_latency, 2),
            "error_rate": round(base_error_rate, 4),
            "cpu_percent": round(min(base_cpu, 100.0), 2),
            "memory_mb": round(base_memory, 2),
            "dependency_latency_ms": round(base_dep_latency, 2),
            "dependency_error_rate": round(base_dep_errors, 4)
        }

    def apply_remediation(self, remediation_type: str, parameters: Dict[str, Any]) -> bool:
        """Executes administrative remediation action on microservice state."""
        if remediation_type == "restore_known_good_config":
            self.active_fault = "none"
            self.fault_parameters = {}
            self.config_version = parameters.get("target_version", "v1.0.0")
            return True
        elif remediation_type == "clear_cache":
            self.cache_size_items = 100
            if self.active_fault == "memory_leak":
                self.active_fault = "none"
            return True
        elif remediation_type == "toggle_circuit_breaker":
            self.circuit_breaker_open = bool(parameters.get("enabled", True))
            return True
        elif remediation_type == "restart_service":
            self.active_fault = "none"
            self.fault_parameters = {}
            self.cache_size_items = 100
            self.circuit_breaker_open = False
            return True
        return False
