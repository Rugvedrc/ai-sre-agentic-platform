import logging
import time
from typing import Dict, Any, List, Optional
from azure_services.foundry_agent_manager import foundry_agent_manager
from azure_services.app_insights import telemetry_logger

logger = logging.getLogger("ai_sre.agents.base")

class BaseAgent:
    """
    Base class for all Microsoft Foundry persistent Agents.
    Handles Foundry agent registration, stateful reasoning, audit logging, and correlation tracking.
    """
    def __init__(self, name: str, system_instructions: str):
        self.name = name
        self.system_instructions = system_instructions
        self.foundry_manager = foundry_agent_manager

    async def initialize(self):
        """
        Registers the persistent agent definition directly inside the Microsoft Foundry project.
        """
        await self.foundry_manager.register_agent(
            agent_name=self.name,
            system_instructions=self.system_instructions,
            description=f"Enterprise Azure AI-SRE {self.name}"
        )

    async def execute_reasoning(
        self,
        prompt: str,
        correlation_id: str,
        context_data: Optional[Dict[str, Any]] = None,
        available_tools: Optional[List[Dict[str, Any]]] = None,
        tool_executors: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        start_time = time.time()
        logger.info(f"Microsoft Foundry Agent [{self.name}] starting execution (correlation_id={correlation_id})")

        response = await self.foundry_manager.execute_agent_reasoning(
            agent_name=self.name,
            system_instruction=self.system_instructions,
            user_prompt=prompt,
            context_data=context_data,
            correlation_id=correlation_id,
            tools=available_tools,
            tool_executors=tool_executors
        )

        duration_ms = (time.time() - start_time) * 1000.0

        # Structured audit log recording
        telemetry_logger.log_event(
            event_name=f"AgentExecution_{self.name}",
            properties={
                "agent_name": self.name,
                "correlation_id": correlation_id,
                "summary": str(response.get("summary") or response.get("probable_root_cause") or "Completed")
            },
            metrics={"duration_ms": duration_ms}
        )

        return response
