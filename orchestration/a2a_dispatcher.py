import logging
import uuid
from typing import Dict, Any
from models.a2a import A2AMessage
from azure_services.service_bus import ServiceBusClient

logger = logging.getLogger("ai_sre.orchestration.a2a_dispatcher")

class A2ADispatcher:
    """
    Event-driven Agent-to-Agent (A2A) Message Dispatcher.
    Routes structured inter-agent messages across Service Bus topics/queues.
    """
    def __init__(self):
        self.service_bus = ServiceBusClient()

    async def send_a2a_message(
        self,
        sender: str,
        receiver: str,
        correlation_id: str,
        payload_type: str,
        payload: Dict[str, Any],
        target_queue: str,
        message_type: str = "TASK_ASSIGNMENT",
        task_ledger: Any = None,
        progress_ledger: Any = None
    ) -> A2AMessage:
        msg = A2AMessage(
            message_id=f"a2a-{uuid.uuid4().hex[:8]}",
            sender_agent=sender,
            receiver_agent=receiver,
            correlation_id=correlation_id,
            message_type=message_type,
            payload_type=payload_type,
            payload=payload,
            task_ledger=task_ledger,
            progress_ledger=progress_ledger,
            target_queue=target_queue
        )

        logger.info(
            f"MAGENTIC A2A DISPATCH [{sender} -> {receiver}] ({message_type}): "
            f"payload='{payload_type}', msg_id='{msg.message_id}', correlation_id='{correlation_id}'"
        )

        await self.service_bus.send_message(
            queue_name=target_queue,
            payload=msg.model_dump(mode="json"),
            correlation_id=correlation_id
        )

        return msg

    async def dispatch_task_assignment(
        self,
        sender: str,
        receiver: str,
        correlation_id: str,
        payload_type: str,
        payload: Dict[str, Any],
        task_ledger: Any,
        progress_ledger: Any,
        target_queue: str
    ) -> A2AMessage:
        return await self.send_a2a_message(
            sender=sender,
            receiver=receiver,
            correlation_id=correlation_id,
            payload_type=payload_type,
            payload=payload,
            target_queue=target_queue,
            message_type="TASK_ASSIGNMENT",
            task_ledger=task_ledger,
            progress_ledger=progress_ledger
        )

    async def dispatch_task_result(
        self,
        sender: str,
        receiver: str,
        correlation_id: str,
        payload_type: str,
        payload: Dict[str, Any],
        task_ledger: Any,
        progress_ledger: Any,
        target_queue: str
    ) -> A2AMessage:
        return await self.send_a2a_message(
            sender=sender,
            receiver=receiver,
            correlation_id=correlation_id,
            payload_type=payload_type,
            payload=payload,
            target_queue=target_queue,
            message_type="TASK_RESULT",
            task_ledger=task_ledger,
            progress_ledger=progress_ledger
        )

    async def broadcast_plan_update(
        self,
        sender: str,
        receiver: str,
        correlation_id: str,
        payload_type: str,
        payload: Dict[str, Any],
        task_ledger: Any,
        progress_ledger: Any,
        target_queue: str
    ) -> A2AMessage:
        return await self.send_a2a_message(
            sender=sender,
            receiver=receiver,
            correlation_id=correlation_id,
            payload_type=payload_type,
            payload=payload,
            target_queue=target_queue,
            message_type="PLAN_UPDATE",
            task_ledger=task_ledger,
            progress_ledger=progress_ledger
        )

a2a_dispatcher = A2ADispatcher()

