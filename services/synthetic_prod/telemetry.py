import asyncio
import logging
import uuid
from datetime import datetime
from azure_services.event_hubs import EventHubTelemetryClient
from services.synthetic_prod.state import ServiceState
from models.telemetry import TelemetryEvent, Environment

logger = logging.getLogger("ai_sre.synthetic_prod.telemetry")

class TelemetryEmitter:
    def __init__(self, service_state: ServiceState, interval_seconds: float = 2.0):
        self.state = service_state
        self.interval = interval_seconds
        self.event_hub_client = EventHubTelemetryClient()
        self._running = False
        self._task = None

    def start(self):
        if not self._running:
            self._running = True
            self._task = asyncio.create_task(self._emit_loop())
            logger.info(f"Telemetry Emitter background loop started (interval={self.interval}s)")

    async def stop(self):
        if self._running:
            self._running = False
            if self._task:
                self._task.cancel()
                try:
                    await self._task
                except asyncio.CancelledError:
                    pass
            logger.info("Telemetry Emitter background loop stopped.")

    async def _emit_loop(self):
        while self._running:
            try:
                metrics = self.state.get_metrics()
                event = TelemetryEvent(
                    timestamp=datetime.utcnow(),
                    service_name="synthetic_prod",
                    environment=Environment(metrics["environment"]),
                    request_count=10,
                    latency_ms=metrics["latency_ms"],
                    error_rate=metrics["error_rate"],
                    cpu_percent=metrics["cpu_percent"],
                    memory_mb=metrics["memory_mb"],
                    dependency_latency_ms=metrics["dependency_latency_ms"],
                    dependency_error_rate=metrics["dependency_error_rate"],
                    active_fault=metrics["active_fault"],
                    config_version=metrics["config_version"],
                    correlation_id=str(uuid.uuid4())
                )
                
                # Emit to Event Hubs client (or mock queue)
                await self.event_hub_client.send_telemetry_batch([event.model_dump(mode="json")])
                await asyncio.sleep(self.interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in telemetry emit loop: {e}", exc_info=True)
                await asyncio.sleep(2.0)
