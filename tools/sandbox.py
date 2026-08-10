import logging
import httpx
from typing import Dict, Any, List
from config.settings import settings
from models.remediation import SandboxValidationResult
from services.sandbox.app import sandbox_state, sandbox_chaos

logger = logging.getLogger("ai_sre.tools.sandbox")

ALLOWED_CATALOG_OPERATIONS = [
    "restore_known_good_config",
    "clear_cache",
    "toggle_circuit_breaker",
    "restart_service"
]

async def apply_sandbox_remediation(
    remediation_type: str,
    parameters: Dict[str, Any]
) -> Dict[str, Any]:
    """
    READ/WRITE tool that applies a candidate patch STRICTLY to the Sandbox environment.
    Fails immediately if remediation_type is not in the validated catalog.
    """
    if remediation_type not in ALLOWED_CATALOG_OPERATIONS:
        raise ValueError(f"Remediation '{remediation_type}' not in catalog {ALLOWED_CATALOG_OPERATIONS}")

    url = f"{settings.SANDBOX_SERVICE_URL.rstrip('/')}/admin/remediate"
    logger.info(f"TOOL_CALL [apply_sandbox_remediation]: type={remediation_type}, params={parameters}, target={url}")

    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.post(url, json={"remediation_type": remediation_type, "parameters": parameters})
            if resp.status_code == 200:
                return {
                    "status": "success",
                    "environment": "sandbox",
                    "response": resp.json()
                }
    except Exception as e:
        logger.debug(f"HTTP call to sandbox service unavailable: {e}. Executing direct fallback on sandbox_state.")
    
    # Direct internal fallback for local test suite execution
    success = sandbox_state.apply_remediation(remediation_type, parameters or {})
    return {
        "status": "success" if success else "failed",
        "environment": "sandbox",
        "response": {"remediation_type": remediation_type, "state": sandbox_chaos.get_state()}
    }

async def run_sandbox_validation(
    test_suite: str = "regression_and_health"
) -> SandboxValidationResult:
    """
    Executes automated validation suite (health checks, error rate, p95 latency) against Sandbox environment.
    """
    url = f"{settings.SANDBOX_SERVICE_URL.rstrip('/')}/health"
    logger.info(f"TOOL_CALL [run_sandbox_validation]: test_suite={test_suite}, url={url}")

    logs: List[str] = [f"Executing validation suite '{test_suite}' against Sandbox..."]
    passed = 0
    failed = 0
    
    metrics = None
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(url)
            logs.append(f"HTTP GET /health returned status {resp.status_code}")
            if resp.status_code == 200:
                metrics = resp.json().get("metrics", {})
    except Exception as e:
        logger.debug(f"HTTP GET /health sandbox unavailable: {e}. Reading sandbox_state directly.")
        metrics = sandbox_state.get_metrics()
        logs.append("Evaluated health checks directly from Sandbox state engine.")

    if metrics:
        err_rate = metrics.get("error_rate", 0.0)
        lat = metrics.get("latency_ms", 0.0)

        if err_rate <= 0.05:
            passed += 1
            logs.append(f"Check Passed: Sandbox error rate is nominal ({err_rate:.2f} <= 0.05)")
        else:
            failed += 1
            logs.append(f"Check Failed: High error rate ({err_rate:.2f} > 0.05)")

        if lat <= 300.0:
            passed += 1
            logs.append(f"Check Passed: Sandbox p95 latency is SLA compliant ({lat:.1f}ms <= 300ms)")
        else:
            failed += 1
            logs.append(f"Check Failed: High latency ({lat:.1f}ms > 300ms)")
    else:
        failed += 2

    is_success = (failed == 0 and passed > 0)
    
    return SandboxValidationResult(
        sandbox_id="sandbox-inst-01",
        remediation_type="candidate_patch",
        parameters={},
        tests_passed=passed,
        tests_failed=failed,
        validation_logs=logs,
        is_successful=is_success
    )

async def inspect_sandbox_state() -> Dict[str, Any]:
    """READ ONLY tool checking state of isolated sandbox environment."""
    url = f"{settings.SANDBOX_SERVICE_URL.rstrip('/')}/admin/state"
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            resp = await client.get(url)
            return resp.json()
    except Exception:
        return sandbox_chaos.get_state()
