import logging
import httpx
from typing import Dict, Any
from config.settings import settings
from services.synthetic_prod.app import state as prod_state
from services.sandbox.app import sandbox_state

logger = logging.getLogger("ai_sre.tools.health")

async def inspect_service_health(target_environment: str = "production") -> Dict[str, Any]:
    """
    READ ONLY tool querying HTTP health status of target environment ('production' or 'sandbox').
    """
    is_sandbox = target_environment.lower() == "sandbox"
    url = settings.SANDBOX_SERVICE_URL if is_sandbox else settings.SYNTHETIC_PROD_URL
    url = f"{url.rstrip('/')}/health"
    
    logger.info(f"TOOL_CALL [inspect_service_health]: target_env={target_environment}, url={url}")
    
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            resp = await client.get(url)
            data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {"body": resp.text}
            return {
                "status": "success",
                "http_code": resp.status_code,
                "environment": target_environment,
                "health_data": data
            }
    except Exception as e:
        logger.debug(f"HTTP health call unavailable: {e}. Falling back to state engine.")
        active_state = sandbox_state if is_sandbox else prod_state
        metrics = active_state.get_metrics()
        is_healthy = metrics["error_rate"] <= 0.05 and metrics["latency_ms"] <= 300.0
        return {
            "status": "success",
            "http_code": 200 if is_healthy else 500,
            "environment": target_environment,
            "health_data": {
                "status": "healthy" if is_healthy else "unhealthy",
                "metrics": metrics
            }
        }
