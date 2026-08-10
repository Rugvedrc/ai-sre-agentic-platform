import logging
from typing import Dict, Any, List
from azure_services.log_analytics import LogAnalyticsClient

logger = logging.getLogger("ai_sre.tools.telemetry")

_log_analytics = LogAnalyticsClient()

async def query_metrics(
    metric_name: str = "p95_latency_ms",
    time_window_minutes: int = 15,
    environment: str = "production"
) -> Dict[str, Any]:
    """
    READ ONLY tool to query telemetry metrics from Log Analytics / App Insights.
    Allowed environments: PROD, SANDBOX.
    """
    logger.info(f"TOOL_CALL [query_metrics]: metric={metric_name}, window={time_window_minutes}m, env={environment}")
    kql = f"telemetry_metrics | where environment == '{environment}' | summarize avg({metric_name}) by bin(timestamp, 1m)"
    results = await _log_analytics.execute_kql_query(kql, timespan_minutes=time_window_minutes)
    
    return {
        "status": "success",
        "metric_name": metric_name,
        "environment": environment,
        "time_window_minutes": time_window_minutes,
        "results": results
    }
