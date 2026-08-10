import asyncio
import json
import logging
from typing import Dict, Any, Callable, Awaitable
from config.settings import settings
from azure_services.identity import get_azure_credential_async

logger = logging.getLogger("ai_sre.azure_services.service_bus")

_mock_queues: Dict[str, asyncio.Queue] = {
    settings.INCIDENT_QUEUE: asyncio.Queue(),
    settings.APPROVAL_QUEUE: asyncio.Queue()
}

class ServiceBusClient:
    def __init__(self):
        self.namespace = settings.SERVICE_BUS_NAMESPACE
        self.mock_mode = settings.MOCK_AZURE_SERVICES

    async def send_message(self, queue_name: str, payload: Dict[str, Any], correlation_id: str = "") -> None:
        """Sends a JSON payload to the target Service Bus queue."""
        if self.mock_mode:
            if queue_name not in _mock_queues:
                _mock_queues[queue_name] = asyncio.Queue()
            msg = {
                "body": payload,
                "correlation_id": correlation_id
            }
            await _mock_queues[queue_name].put(msg)
            logger.info(f"[MOCK SERVICE BUS] Published message to queue '{queue_name}' (correlation_id={correlation_id})")
            return

        try:
            from azure.servicebus.aio import ServiceBusClient as AzureServiceBusClient
            from azure.servicebus import ServiceBusMessage

            credential = get_azure_credential_async()
            fully_qualified_namespace = self.namespace if "." in self.namespace else f"{self.namespace}.servicebus.windows.net"

            async with AzureServiceBusClient(
                fully_qualified_namespace=fully_qualified_namespace,
                credential=credential
            ) as client:
                sender = client.get_queue_sender(queue_name=queue_name)
                async with sender:
                    message_str = json.dumps(payload)
                    sb_msg = ServiceBusMessage(message_str, correlation_id=correlation_id)
                    await sender.send_messages(sb_msg)
            logger.info(f"Published message to Service Bus queue '{queue_name}'")
        except Exception as e:
            logger.warning(f"Live Azure Service Bus failed ({e}). Falling back to internal queue.")
            if queue_name not in _mock_queues:
                _mock_queues[queue_name] = asyncio.Queue()
            msg = {
                "body": payload,
                "correlation_id": correlation_id
            }
            await _mock_queues[queue_name].put(msg)
            logger.info(f"[FALLBACK SERVICE BUS] Published message to internal queue '{queue_name}'")

    async def consume_messages(
        self,
        queue_name: str,
        handler: Callable[[Dict[str, Any], str], Awaitable[None]],
        max_wait_seconds: float = 2.0
    ) -> None:
        """Continuously listens on a Service Bus queue and dispatches received items to handler."""
        logger.info(f"Starting listener on Service Bus queue '{queue_name}'...")

        if self.mock_mode:
            if queue_name not in _mock_queues:
                _mock_queues[queue_name] = asyncio.Queue()
            queue = _mock_queues[queue_name]
            
            while True:
                try:
                    msg = await queue.get()
                    payload = msg["body"]
                    correlation_id = msg.get("correlation_id", "")
                    await handler(payload, correlation_id)
                    queue.task_done()
                except asyncio.CancelledError:
                    logger.info(f"Mock queue listener for '{queue_name}' cancelled.")
                    break
                except Exception as e:
                    logger.error(f"Error handling message from mock queue '{queue_name}': {e}", exc_info=True)
                    await asyncio.sleep(1.0)
            return

        try:
            from azure.servicebus.aio import ServiceBusClient as AzureServiceBusClient

            credential = get_azure_credential_async()
            fully_qualified_namespace = self.namespace if "." in self.namespace else f"{self.namespace}.servicebus.windows.net"

            async with AzureServiceBusClient(
                fully_qualified_namespace=fully_qualified_namespace,
                credential=credential
            ) as client:
                receiver = client.get_queue_receiver(queue_name=queue_name)
                async with receiver:
                    async for msg in receiver:
                        try:
                            body_str = str(msg)
                            payload = json.loads(body_str)
                            correlation_id = msg.correlation_id or ""
                            await handler(payload, correlation_id)
                            await receiver.complete_message(msg)
                        except Exception as ex:
                            logger.error(f"Error processing Service Bus message: {ex}", exc_info=True)
                            await receiver.abandon_message(msg)
        except Exception as e:
            logger.error(f"Azure Service Bus receiver failed on queue '{queue_name}': {e}", exc_info=True)
            raise
