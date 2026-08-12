import asyncio
import logging
from azure_services.service_bus import ServiceBusClient
from orchestration.workflow import WorkflowOrchestrator
from models.incident import IncidentEvent
from models.a2a import A2AMessage
from config.settings import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ai_sre.orchestration.incident_worker")

class IncidentWorker:
    def __init__(self):
        self.orchestrator = WorkflowOrchestrator()
        self.service_bus = ServiceBusClient()

    async def start(self):
        logger.info("Starting Event-Driven A2A Incident Worker listener on Service Bus queue...")

        async def handle_incident_message(payload: dict, correlation_id: str):
            try:
                # Handle structured A2AMessage envelope vs raw IncidentEvent payload
                if "message_type" in payload and "sender_agent" in payload:
                    a2a_msg = A2AMessage(**payload)
                    logger.info(f"A2A Message Router received '{a2a_msg.message_type}' [{a2a_msg.sender_agent} -> {a2a_msg.receiver_agent}] (correlation_id={correlation_id})")
                    if a2a_msg.payload_type == "IncidentEvent" and a2a_msg.receiver_agent == "LeadOrchestrator":
                        incident = IncidentEvent(**a2a_msg.payload)
                        await self.orchestrator.process_incident(incident)
                else:
                    incident = IncidentEvent(**payload)
                    logger.info(f"Incident Worker picked up raw incident '{incident.incident_id}' from queue.")
                    await self.orchestrator.process_incident(incident)
            except Exception as e:
                logger.error(f"Error processing Service Bus message: {e}", exc_info=True)

        await self.service_bus.consume_messages(
            queue_name=settings.INCIDENT_QUEUE,
            handler=handle_incident_message
        )

if __name__ == "__main__":
    worker = IncidentWorker()
    asyncio.run(worker.start())
