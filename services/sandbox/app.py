import logging
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Dict, Any, Optional

from models.telemetry import Environment
from services.synthetic_prod.state import ServiceState
from services.synthetic_prod.chaos import ChaosEngine

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ai_sre.sandbox")

sandbox_state = ServiceState(environment=Environment.SANDBOX)
sandbox_chaos = ChaosEngine(sandbox_state)

app = FastAPI(
    title="Sandbox Microservice",
    version="1.0.0",
    description="Isolated Sandbox application instance for validating candidate remediations."
)

class RemediateRequest(BaseModel):
    remediation_type: str
    parameters: Optional[Dict[str, Any]] = None

class ChaosInjectRequest(BaseModel):
    fault_type: str
    parameters: Optional[Dict[str, Any]] = None

@app.get("/health")
async def health_check():
    metrics = sandbox_state.get_metrics()
    is_healthy = metrics["error_rate"] <= 0.05 and metrics["latency_ms"] <= 300.0
    return {
        "status": "healthy" if is_healthy else "unhealthy",
        "environment": "sandbox",
        "metrics": metrics
    }

@app.get("/admin/state")
async def get_state():
    return {
        "sandbox_state": sandbox_chaos.get_state(),
        "metrics": sandbox_state.get_metrics()
    }

@app.post("/admin/chaos/inject")
async def inject_chaos(req: ChaosInjectRequest):
    return sandbox_chaos.inject_fault(req.fault_type, req.parameters)

@app.post("/admin/remediate")
async def apply_remediation(req: RemediateRequest):
    success = sandbox_state.apply_remediation(req.remediation_type, req.parameters or {})
    if not success:
        raise HTTPException(status_code=400, detail=f"Invalid sandbox remediation '{req.remediation_type}'")
    return {
        "status": "applied_sandbox",
        "remediation_type": req.remediation_type,
        "state": sandbox_chaos.get_state()
    }

@app.post("/admin/reset")
async def reset_sandbox():
    sandbox_state.apply_remediation("restore_known_good_config", {"target_version": "v1.0.0"})
    return {"status": "reset_complete"}
