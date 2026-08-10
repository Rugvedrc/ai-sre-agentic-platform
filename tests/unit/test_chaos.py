from services.synthetic_prod.state import ServiceState
from services.synthetic_prod.chaos import ChaosEngine

def test_chaos_engine_injection_and_clear():
    state = ServiceState()
    chaos = ChaosEngine(state)

    res = chaos.inject_fault("latency_degradation", {"added_latency_ms": 950.0})
    assert res["status"] == "injected"
    assert state.active_fault == "latency_degradation"
    
    metrics = state.get_metrics()
    assert metrics["latency_ms"] > 900.0

    clear_res = chaos.clear_fault()
    assert clear_res["status"] == "cleared"
    assert state.active_fault == "none"
