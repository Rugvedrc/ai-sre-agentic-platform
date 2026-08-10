import logging
from typing import Dict, Any
from azure_services.log_analytics import LogAnalyticsClient

logger = logging.getLogger("ai_sre.tools.deployments")
_log_analytics = LogAnalyticsClient()

async def inspect_recent_deployments(limit: int = 5) -> Dict[str, Any]:
    """
    READ ONLY tool inspecting recent deployment changes, image tags, or configuration pushes.
    """
    logger.info(f"TOOL_CALL [inspect_recent_deployments]: limit={limit}")
    kql = f"deployments_logs | take {min(limit, 10)}"
    results = await _log_analytics.execute_kql_query(kql, timespan_minutes=120)
    
    return {
        "status": "success",
        "recent_deployments": results
    }
