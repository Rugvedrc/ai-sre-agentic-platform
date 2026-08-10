import asyncio
import logging
from fastapi import FastAPI
from services.control_plane.routes import router
from services.control_plane.approval_manager import approval_manager
from models.approval import ApprovalRequestPayload
from azure_services.service_bus import ServiceBusClient
from config.settings import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ai_sre.control_plane")

app = FastAPI(
    title="Human Approval Control Plane API",
    version="1.0.0",
    description="Human operator approval gate for production microservice remediation."
)

app.include_router(router)

_listener_task = None

async def _service_bus_approval_listener():
    sb_client = ServiceBusClient()
    
    async def handle_approval_payload(payload: dict, correlation_id: str):
        try:
            req = ApprovalRequestPayload(**payload)
            approval_manager.register_request(req)
        except Exception as e:
            logger.error(f"Failed to parse incoming approval request: {e}")

    logger.info("Starting Service Bus listener for Human Approval Control Plane...")
    try:
        await sb_client.consume_messages(
            queue_name=settings.APPROVAL_QUEUE,
            handler=handle_approval_payload
        )
    except asyncio.CancelledError:
        logger.info("Approval listener task cancelled.")
    except Exception as e:
        logger.error(f"Approval listener loop error: {e}")

@app.on_event("startup")
async def startup():
    global _listener_task
    _listener_task = asyncio.create_task(_service_bus_approval_listener())

@app.on_event("shutdown")
async def shutdown():
    if _listener_task:
        _listener_task.cancel()

@app.get("/")
async def root():
    return {
        "service": "Human Approval Control Plane",
        "status": "online",
        "pending_approvals": len(approval_manager.list_requests())
    }
