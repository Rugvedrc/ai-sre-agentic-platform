import asyncio
import os
import logging
from typing import Dict, Any, Optional
from fastapi import FastAPI, HTTPException, Response, status
from pydantic import BaseModel

from models.telemetry import Environment
from services.synthetic_prod.state import ServiceState
from services.synthetic_prod.chaos import ChaosEngine
from services.synthetic_prod.telemetry import TelemetryEmitter

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ai_sre.synthetic_prod")

env_setting = os.environ.get("ENVIRONMENT", "production").lower()
env_enum = Environment.SANDBOX if env_setting == "sandbox" else Environment.PRODUCTION

state = ServiceState(environment=env_enum)
chaos_engine = ChaosEngine(state)
telemetry_emitter = TelemetryEmitter(state, interval_seconds=2.0)

app = FastAPI(
    title=f"Synthetic Microservice ({env_setting.capitalize()})",
    version="1.0.0",
    description="Simulated production microservice emitting telemetry with chaos injection capabilities."
)

@app.on_event("startup")
async def startup_event():
    telemetry_emitter.start()

@app.on_event("shutdown")
async def shutdown_event():
    await telemetry_emitter.stop()

class ChaosInjectRequest(BaseModel):
    fault_type: str
    parameters: Optional[Dict[str, Any]] = None

class RemediateRequest(BaseModel):
    remediation_type: str
    parameters: Optional[Dict[str, Any]] = None

@app.get("/health")
async def health_check(response: Response):
    metrics = state.get_metrics()
    if metrics["error_rate"] > 0.3 or metrics["latency_ms"] > 2000.0:
        response.status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
        return {
            "status": "unhealthy",
            "environment": state.environment.value,
            "metrics": metrics
        }
    return {
        "status": "healthy",
        "environment": state.environment.value,
        "metrics": metrics
    }

@app.get("/api/orders")
async def get_orders():
    metrics = state.get_metrics()
    await asyncio.sleep(metrics["latency_ms"] / 1000.0)
    if metrics["error_rate"] > 0.1 and (metrics["error_rate"] > 0.4 or metrics["latency_ms"] > 500):
        raise HTTPException(status_code=500, detail="Database processing exception in /api/orders")
    return {"status": "success", "orders": [{"id": 101, "item": "Turbine Sensor Unit"}]}

@app.get("/api/products")
async def get_products():
    metrics = state.get_metrics()
    await asyncio.sleep(metrics["latency_ms"] / 1000.0)
    return {"status": "success", "products": [{"id": 1, "name": "Telemetry Gateway"}]}

@app.get("/api/recommendations")
async def get_recommendations():
    metrics = state.get_metrics()
    if metrics["dependency_error_rate"] > 0.5:
        raise HTTPException(status_code=503, detail="External Recommendation API unavailable")
    await asyncio.sleep(metrics["dependency_latency_ms"] / 1000.0)
    return {"status": "success", "recommendations": ["Maintenance Kit Alpha"]}

@app.get("/metrics")
async def get_current_metrics():
    return state.get_metrics()

@app.get("/admin/state")
async def get_admin_state():
    return chaos_engine.get_state()

@app.post("/admin/chaos/inject")
async def inject_chaos(req: ChaosInjectRequest):
    try:
        res = chaos_engine.inject_fault(req.fault_type, req.parameters)
        return res
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/admin/chaos/clear")
async def clear_chaos():
    return chaos_engine.clear_fault()

@app.post("/admin/remediate")
async def execute_remediation(req: RemediateRequest):
    success = state.apply_remediation(req.remediation_type, req.parameters or {})
    if not success:
        raise HTTPException(status_code=400, detail=f"Unsupported remediation_type '{req.remediation_type}'")
    return {
        "status": "applied",
        "remediation_type": req.remediation_type,
        "current_state": chaos_engine.get_state()
    }
