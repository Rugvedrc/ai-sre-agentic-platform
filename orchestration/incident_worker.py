import asyncio
import logging
from azure_services.service_bus import ServiceBusClient
from orchestration.workflow import WorkflowOrchestrator
from models.incident import IncidentEvent
from config.settings import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ai_sre.orchestration.incident_worker")

class IncidentWorker:
    def __init__(self):
        self.orchestrator = WorkflowOrchestrator()
        self.service_bus = ServiceBusClient()

    async def start(self):
        logger.info("Starting Incident Worker listener on Service Bus incidents queue...")

        async def handle_incident_message(payload: dict, correlation_id: str):
            try:
                incident = IncidentEvent(**payload)
                logger.info(f"Incident Worker picked up incident '{incident.incident_id}' from queue.")
                await self.orchestrator.process_incident(incident)
            except Exception as e:
                logger.error(f"Error processing incident message: {e}", exc_info=True)

        await self.service_bus.consume_messages(
            queue_name=settings.INCIDENT_QUEUE,
            handler=handle_incident_message
        )

if __name__ == "__main__":
    worker = IncidentWorker()
    asyncio.run(worker.start())
