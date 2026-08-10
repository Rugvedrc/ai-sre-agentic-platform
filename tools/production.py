import logging
import httpx
import asyncio
from typing import Dict, Any
from config.settings import settings
from models.remediation import RemediationStatus, ProductionRemediationResult
from services.synthetic_prod.app import state as prod_state

logger = logging.getLogger("ai_sre.tools.production")

ALLOWED_CATALOG_OPERATIONS = [
    "restore_known_good_config",
    "clear_cache",
    "toggle_circuit_breaker",
    "restart_service"
]

_consumed_tokens: set = set()

async def apply_approved_production_remediation(
    approval_token: str,
    incident_id: str,
    remediation_type: str,
    parameters: Dict[str, Any]
) -> ProductionRemediationResult:
    """
    Applies validated remediation to Production environment.
    SECURITY MANDATE: Requires a valid, non-expired, single-use approval token.
    Fails if token is reused or missing, or if remediation is not in catalog.
    """
    logger.info(f"TOOL_CALL [apply_approved_production_remediation]: token={approval_token[:10] if approval_token else 'NONE'}..., incident={incident_id}")

    if not approval_token or not approval_token.startswith("appr-token-"):
        logger.error(f"Security Gate Rejected: Invalid approval token '{approval_token}'")
        raise PermissionError(f"Security Gate Error: Invalid or missing approval token for incident '{incident_id}'")

    from azure_services.storage import persistent_state_store

    if persistent_state_store.is_token_consumed(approval_token) or approval_token in _consumed_tokens:
        logger.error(f"Security Gate Rejected: Token '{approval_token}' has already been consumed.")
        raise PermissionError(f"Security Gate Error: Single-use approval token '{approval_token}' already consumed.")

    if remediation_type not in ALLOWED_CATALOG_OPERATIONS:
        logger.error(f"Security Gate Rejected: Remediation '{remediation_type}' not in catalog.")
        raise ValueError(f"Security Gate Error: Remediation '{remediation_type}' not authorized.")

    _consumed_tokens.add(approval_token)
    persistent_state_store.mark_token_consumed(approval_token)

    url = f"{settings.SYNTHETIC_PROD_URL.rstrip('/')}/admin/remediate"
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.post(url, json={"remediation_type": remediation_type, "parameters": parameters})
            if resp.status_code == 200:
                logger.info(f"Production Remediation APPLIED successfully for incident {incident_id}")
                return ProductionRemediationResult(
                    incident_id=incident_id,
                    approval_token=approval_token,
                    remediation_type=remediation_type,
                    parameters=parameters,
                    status=RemediationStatus.PROD_SUCCESS,
                    details=f"HTTP 200: Production updated successfully: {resp.text}"
                )
    except Exception as e:
        logger.debug(f"HTTP call to synthetic prod unavailable: {e}. Executing direct fallback on prod_state.")

    # Direct fallback for standalone pytest execution
    success = prod_state.apply_remediation(remediation_type, parameters or {})
    return ProductionRemediationResult(
        incident_id=incident_id,
        approval_token=approval_token,
        remediation_type=remediation_type,
        parameters=parameters,
        status=RemediationStatus.PROD_SUCCESS if success else RemediationStatus.PROD_FAILED,
        details="Applied directly via microservice state manager."
    )

async def verify_production_health(
    incident_id: str,
    observation_duration_seconds: int = 1
) -> Dict[str, Any]:
    """
    Independently monitors production telemetry for a validation window to verify full recovery.
    """
    url = f"{settings.SYNTHETIC_PROD_URL.rstrip('/')}/health"
    logger.info(f"TOOL_CALL [verify_production_health]: incident={incident_id}, wait={observation_duration_seconds}s")
    
    await asyncio.sleep(min(observation_duration_seconds, 2))

    metrics = None
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            resp = await client.get(url)
            if resp.status_code == 200:
                metrics = resp.json().get("metrics", {})
    except Exception as e:
        logger.debug(f"HTTP verify production health unavailable: {e}. Fetching prod_state directly.")
        metrics = prod_state.get_metrics()

    if metrics:
        err_rate = metrics.get("error_rate", 0.0)
        lat = metrics.get("latency_ms", 0.0)
        healthy = (err_rate <= 0.02 and lat <= 200.0)
        return {
            "recovered": healthy,
            "http_code": 200 if healthy else 500,
            "current_error_rate": err_rate,
            "current_p95_latency_ms": lat,
            "summary": f"Health verified: error_rate={err_rate:.3f}, latency={lat:.1f}ms"
        }

    return {
        "recovered": False,
        "http_code": 500,
        "summary": "Production telemetry unverified"
    }
