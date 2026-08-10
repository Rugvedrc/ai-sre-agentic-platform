import logging
import httpx
from datetime import datetime, timedelta
from typing import Dict, Any, List
from config.settings import settings
from azure_services.identity import get_azure_credential

logger = logging.getLogger("ai_sre.azure_services.log_analytics")

class LogAnalyticsClient:
    def __init__(self):
        self.workspace_id = settings.LOG_ANALYTICS_WORKSPACE_ID
        self.mock_mode = settings.MOCK_AZURE_SERVICES

    async def execute_kql_query(self, kql_query: str, timespan_minutes: int = 30) -> List[Dict[str, Any]]:
        logger.info(f"Executing KQL query (timespan={timespan_minutes}m): {kql_query}")

        if self.mock_mode or not self.workspace_id or self.workspace_id == "00000000-0000-0000-0000-000000000000":
            return await self._mock_kql_query(kql_query, timespan_minutes)

        try:
            from azure.monitor.query.aio import LogsQueryClient
            from azure.monitor.query import LogsQueryStatus

            credential = get_azure_credential()
            client = LogsQueryClient(credential=credential)
            async with client:
                response = await client.query_workspace(
                    workspace_id=self.workspace_id,
                    query=kql_query,
                    timespan=timedelta(minutes=timespan_minutes)
                )

                if response.status == LogsQueryStatus.SUCCESS:
                    results = []
                    for table in response.tables:
                        columns = [c for c in table.columns]
                        for row in table.rows:
                            results.append(dict(zip(columns, row)))
                    return results
                else:
                    logger.error(f"KQL query failed with status: {response.status}")
                    return []
        except Exception as e:
            logger.error(f"Azure Log Analytics KQL execution failed: {e}")
            if self.mock_mode:
                return await self._mock_kql_query(kql_query, timespan_minutes)
            raise RuntimeError(f"Azure Log Analytics query failed: {e}")

    async def _mock_kql_query(self, kql_query: str, timespan_minutes: int) -> List[Dict[str, Any]]:
        query_lower = kql_query.lower()
        now = datetime.utcnow().isoformat()
        
        prod_url = settings.SYNTHETIC_PROD_URL.rstrip('/')
        admin_state = {}
        health_state = {}
        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                resp = await client.get(f"{prod_url}/admin/state")
                if resp.status_code == 200:
                    admin_state = resp.json()
                resp_h = await client.get(f"{prod_url}/health")
                if resp_h.status_code in [200, 500, 503]:
                    health_state = resp_h.json()
        except Exception as e:
            logger.debug(f"Mock KQL fetch from synthetic app unavailable: {e}")

        fault = admin_state.get("active_fault", "none")
        version = admin_state.get("config_version", "v1.0.0")
        error_rate = health_state.get("metrics", {}).get("error_rate", 0.0)
        p95_latency = health_state.get("metrics", {}).get("latency_ms", 45.0)

        if "exception" in query_lower or "error" in query_lower:
            if fault in ["error_spike", "dependency_failure"] or error_rate > 0.05:
                return [
                    {
                        "timestamp": now,
                        "service": "synthetic_prod",
                        "level": "ERROR",
                        "message": f"HTTP 500 InternalServerError: Active fault simulated [{fault}]",
                        "exception_type": "DependencyFailureException" if fault == "dependency_failure" else "RuntimeError",
                        "count": 42
                    }
                ]
            return []

        if "deploy" in query_lower or "config" in query_lower:
            return [
                {
                    "timestamp": now,
                    "service": "synthetic_prod",
                    "version": version,
                    "active_fault": fault,
                    "deployed_by": "sre-cd-pipeline"
                }
            ]

        return [
            {
                "timestamp": now,
                "service": "synthetic_prod",
                "environment": "production",
                "error_rate": error_rate,
                "p95_latency_ms": p95_latency,
                "cpu_utilization": health_state.get("metrics", {}).get("cpu_percent", 25.0),
                "memory_mb": health_state.get("metrics", {}).get("memory_mb", 180.0),
                "active_fault": fault,
                "version": version
            }
        ]
