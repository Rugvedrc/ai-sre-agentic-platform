import logging
from typing import Dict, Any, List
from azure_services.log_analytics import LogAnalyticsClient

logger = logging.getLogger("ai_sre.tools.logs")
_log_analytics = LogAnalyticsClient()

async def query_application_logs(
    kql_filter: str = "level == 'ERROR'",
    limit: int = 50,
    time_window_minutes: int = 30
) -> Dict[str, Any]:
    """
    READ ONLY tool executing KQL filters against Azure Log Analytics.
    Allowed environment: PROD. Max limit capped at 100.
    """
    safe_limit = min(max(1, limit), 100)
    kql = f"appinsights_logs | where {kql_filter} | take {safe_limit}"
    logger.info(f"TOOL_CALL [query_application_logs]: limit={safe_limit}, filter={kql_filter}")
    results = await _log_analytics.execute_kql_query(kql, timespan_minutes=time_window_minutes)
    
    return {
        "status": "success",
        "filter_applied": kql_filter,
        "record_count": len(results),
        "logs": results
    }

async def query_recent_exceptions(time_window_minutes: int = 15) -> Dict[str, Any]:
    """READ ONLY tool retrieving recent unhandled exceptions."""
    kql = "appinsights_logs | where level == 'ERROR' or level == 'CRITICAL' | summarize count() by exception_type, message"
    results = await _log_analytics.execute_kql_query(kql, timespan_minutes=time_window_minutes)
    return {
        "status": "success",
        "exceptions": results
    }

async def query_dependency_failures(time_window_minutes: int = 15) -> Dict[str, Any]:
    """READ ONLY tool checking for external dependency failures or timeouts."""
    kql = "appinsights_logs | where message contains 'dependency' or message contains '503'"
    results = await _log_analytics.execute_kql_query(kql, timespan_minutes=time_window_minutes)
    return {
        "status": "success",
        "dependency_failures": results
    }
