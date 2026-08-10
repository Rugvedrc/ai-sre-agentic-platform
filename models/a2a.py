from datetime import datetime
from typing import Dict, Any, Optional
from pydantic import BaseModel, Field

class A2AMessage(BaseModel):
    """
    Standardized Agent-to-Agent (A2A) Message Envelope for inter-agent communication.
    """
    message_id: str = Field(description="Unique message identifier")
    sender_agent: str = Field(description="Name of the sending Foundry Agent")
    receiver_agent: str = Field(description="Name of the receiving Foundry Agent")
    correlation_id: str = Field(description="Tracking correlation identifier across the incident lifecycle")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="UTC timestamp of dispatch")
    payload_type: str = Field(description="Schema type of the message payload")
    payload: Dict[str, Any] = Field(description="Structured message payload content")
