import logging
import json
from datetime import datetime
from typing import Dict, Any, Optional
from config.settings import settings

logger = logging.getLogger("ai_sre.telemetry")

class ApplicationInsightsLogger:
    def __init__(self):
        self.connection_string = settings.APPLICATION_INSIGHTS_CONNECTION_STRING
        self.mock_mode = settings.MOCK_AZURE_SERVICES or not self.connection_string

    def log_event(
        self,
        event_name: str,
        properties: Optional[Dict[str, Any]] = None,
        metrics: Optional[Dict[str, float]] = None
    ) -> None:
        payload = {
            "timestamp": datetime.utcnow().isoformat(),
            "event_name": event_name,
            "properties": properties or {},
            "metrics": metrics or {}
        }
        logger.info(f"AUDIT_TRACE: {json.dumps(payload)}")

telemetry_logger = ApplicationInsightsLogger()
