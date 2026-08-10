import logging
from typing import Dict, Any
from services.synthetic_prod.state import ServiceState

logger = logging.getLogger("ai_sre.chaos")

class ChaosEngine:
    def __init__(self, service_state: ServiceState):
        self.state = service_state

    def inject_fault(self, fault_type: str, parameters: Dict[str, Any] = None) -> Dict[str, Any]:
        """Injects a failure scenario into the microservice."""
        valid_faults = [
            "latency_degradation",
            "error_spike",
            "memory_leak",
            "dependency_failure",
            "resource_exhaustion"
        ]
        if fault_type not in valid_faults:
            raise ValueError(f"Invalid fault_type '{fault_type}'. Valid choices: {valid_faults}")

        self.state.active_fault = fault_type
        self.state.fault_parameters = parameters or {}
        logger.warning(f"CHAOS INJECTED: fault_type={fault_type}, params={parameters}")
        
        return {
            "status": "injected",
            "active_fault": self.state.active_fault,
            "parameters": self.state.fault_parameters
        }

    def clear_fault(self) -> Dict[str, Any]:
        """Clears any active failure scenario."""
        previous_fault = self.state.active_fault
        self.state.active_fault = "none"
        self.state.fault_parameters = {}
        logger.info(f"CHAOS CLEARED: previous_fault={previous_fault}")
        
        return {
            "status": "cleared",
            "previous_fault": previous_fault
        }

    def get_state(self) -> Dict[str, Any]:
        """Returns the current chaos engine status."""
        return {
            "active_fault": self.state.active_fault,
            "fault_parameters": self.state.fault_parameters,
            "environment": self.state.environment.value,
            "config_version": self.state.config_version
        }
