import asyncio
import json
import logging
from typing import List, Dict, Any, Callable, Awaitable
from config.settings import settings
from azure_services.identity import get_azure_credential_async

logger = logging.getLogger("ai_sre.azure_services.event_hubs")

_mock_telemetry_queue: asyncio.Queue = asyncio.Queue()

class EventHubTelemetryClient:
    def __init__(self):
        self.namespace = settings.EVENT_HUB_NAMESPACE
        self.eventhub_name = settings.EVENT_HUB_NAME
        self.mock_mode = settings.MOCK_AZURE_SERVICES

    async def send_telemetry_batch(self, events: List[Dict[str, Any]]) -> None:
        """Sends a batch of telemetry event dicts to Event Hubs."""
        if self.mock_mode:
            for event in events:
                await _mock_telemetry_queue.put(event)
            logger.debug(f"[MOCK EVENT HUBS] Emitted batch of {len(events)} telemetry events")
            return

        try:
            from azure.eventhub.aio import EventHubProducerClient
            from azure.eventhub import EventData

            credential = get_azure_credential_async()
            fully_qualified_namespace = self.namespace if "." in self.namespace else f"{self.namespace}.servicebus.windows.net"
            
            async with EventHubProducerClient(
                fully_qualified_namespace=fully_qualified_namespace,
                eventhub_name=self.eventhub_name,
                credential=credential
            ) as producer:
                batch = await producer.create_batch()
                for event in events:
                    event_data = EventData(json.dumps(event))
                    try:
                        batch.add(event_data)
                    except ValueError:
                        await producer.send_batch(batch)
                        batch = await producer.create_batch()
                        batch.add(event_data)
                if len(batch) > 0:
                    await producer.send_batch(batch)
            logger.info(f"Successfully published {len(events)} events to Event Hub {self.eventhub_name}")
        except Exception as e:
            logger.warning(f"Live Azure Event Hubs send failed ({e}). Falling back to internal queue.")
            for event in events:
                await _mock_telemetry_queue.put(event)

    async def consume_telemetry_stream(
        self,
        handler: Callable[[List[Dict[str, Any]]], Awaitable[None]],
        batch_size: int = 10,
        max_wait_seconds: float = 1.0
    ) -> None:
        """Continuously consumes telemetry events from Event Hubs (or mock queue)."""
        logger.info("Starting Event Hubs telemetry consumer loop...")
        
        if self.mock_mode:
            while True:
                events = []
                try:
                    while len(events) < batch_size:
                        try:
                            item = await asyncio.wait_for(_mock_telemetry_queue.get(), timeout=max_wait_seconds)
                            events.append(item)
                            _mock_telemetry_queue.task_done()
                        except asyncio.TimeoutError:
                            break
                    if events:
                        await handler(events)
                    else:
                        await asyncio.sleep(0.5)
                except asyncio.CancelledError:
                    logger.info("Mock Event Hubs consumer loop cancelled.")
                    break
                except Exception as e:
                    logger.error(f"Error in mock Event Hubs consumer handler: {e}", exc_info=True)
                    await asyncio.sleep(1.0)
            return

        try:
            from azure.eventhub.aio import EventHubConsumerClient

            credential = get_azure_credential_async()
            fully_qualified_namespace = self.namespace if "." in self.namespace else f"{self.namespace}.servicebus.windows.net"
            checkpoint_store = None
            if settings.AZURE_STORAGE_CONNECTION_STRING:
                try:
                    from azure.eventhub.extensions.checkpointstoreblobaio import BlobCheckpointStore
                    checkpoint_store = BlobCheckpointStore.from_connection_string(
                        settings.AZURE_STORAGE_CONNECTION_STRING,
                        container_name=settings.CONTAINER_NAME_CHECKPOINTS
                    )
                    logger.info("Integrated Azure BlobCheckpointStore for persistent Event Hubs stream offset tracking.")
                except Exception as e:
                    logger.warning(f"Failed to initialize BlobCheckpointStore ({e}). Using in-memory checkpointing.")

            consumer = EventHubConsumerClient(
                fully_qualified_namespace=fully_qualified_namespace,
                eventhub_name=self.eventhub_name,
                consumer_group=settings.EVENT_HUB_CONSUMER_GROUP,
                credential=credential,
                checkpoint_store=checkpoint_store
            )

            async def process_event_batch(partition_context, events_batch):
                parsed = []
                for event in events_batch:
                    try:
                        data = json.loads(event.body_as_str())
                        parsed.append(data)
                    except Exception:
                        pass
                if parsed:
                    await handler(parsed)
                await partition_context.update_checkpoint()

            async with consumer:
                await consumer.receive_batch(
                    on_event_batch=process_event_batch,
                    max_batch_size=batch_size,
                    max_wait_time=max_wait_seconds
                )
        except Exception as e:
            logger.error(f"Azure Event Hubs consumer failed: {e}", exc_info=True)
            raise
