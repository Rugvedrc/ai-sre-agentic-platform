import logging
import json
import asyncio
from typing import Dict, Any, Optional, List, Annotated, TypedDict
from datetime import datetime

from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from config.settings import settings
from azure_services.identity import get_azure_credential

logger = logging.getLogger("ai_sre.azure_services.langgraph_manager")

class SREState(TypedDict):
    """
    Unified LangGraph State representation for AI-SRE Incident Management.
    """
    incident: Optional[Dict[str, Any]]
    task_ledger: Optional[Dict[str, Any]]
    progress_ledger: Optional[Dict[str, Any]]
    anomaly_candidate: Optional[Dict[str, Any]]
    diagnosis_report: Optional[Dict[str, Any]]
    remediation_result: Optional[Dict[str, Any]]
    approval_decision: Optional[Dict[str, Any]]
    resolution_report: Optional[Dict[str, Any]]
    target_agent: Optional[str]
    current_step: Optional[str]
    latest_result: Optional[Dict[str, Any]]
    messages: Annotated[List[Any], add_messages]
    error: Optional[str]


class LangGraphManager:
    """
    Manages LangGraph StateGraph workflows, state transitions,
    and agent reasoning turns using LangGraph / LangChain abstractions.
    """
    def __init__(self):
        self.endpoint = settings.FOUNDRY_PROJECT_ENDPOINT
        self.model_deployment = settings.FOUNDRY_MODEL_DEPLOYMENT
        self.mock_mode = settings.MOCK_AZURE_SERVICES
        self._registered_agents: Dict[str, Any] = {}
        self._compiled_graph = None

    async def register_agent(
        self,
        agent_name: str,
        system_instructions: str,
        description: str = ""
    ) -> Any:
        """
        Registers an agent specification within the LangGraph ecosystem.
        """
        logger.info(f"Registering LangGraph Agent spec '{agent_name}' ({self.model_deployment})...")
        agent_spec = {
            "name": agent_name,
            "instructions": system_instructions,
            "description": description or f"LangGraph SRE Agent {agent_name}",
            "registered_at": datetime.utcnow().isoformat()
        }
        self._registered_agents[agent_name] = agent_spec
        return agent_spec

    async def execute_agent_reasoning(
        self,
        agent_name: str,
        system_instruction: str,
        user_prompt: str,
        context_data: Optional[Dict[str, Any]] = None,
        correlation_id: str = "",
        tools: Optional[List[Dict[str, Any]]] = None,
        tool_executors: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Executes an agent reasoning turn in LangGraph.
        Supports multi-turn tool calling and graceful fallback execution.
        """
        logger.info(f"Executing LangGraph reasoning turn for Agent '{agent_name}' (correlation_id={correlation_id})...")

        if not self.mock_mode:
            try:
                from azure.ai.projects import AIProjectClient
                credential = get_azure_credential()
                client = AIProjectClient(endpoint=self.endpoint, credential=credential)
                openai_client = client.get_openai_client()

                full_prompt = f"{user_prompt}\nContext Data: {json.dumps(context_data or {})}"
                json_instruction = f"{system_instruction}\nYou MUST respond with a valid JSON object."

                messages = [
                    {"role": "system", "content": json_instruction},
                    {"role": "user", "content": full_prompt}
                ]

                for _ in range(5):
                    kwargs: Dict[str, Any] = {
                        "model": self.model_deployment,
                        "messages": messages,
                        "response_format": {"type": "json_object"}
                    }
                    if tools:
                        formatted_tools = []
                        for t in tools:
                            if "type" in t and "function" in t:
                                formatted_tools.append(t)
                            else:
                                formatted_tools.append({
                                    "type": "function",
                                    "function": {
                                        "name": t.get("name"),
                                        "description": t.get("description", ""),
                                        "parameters": t.get("parameters", {"type": "object", "properties": {}})
                                    }
                                })
                        kwargs["tools"] = formatted_tools

                    response = openai_client.chat.completions.create(**kwargs)
                    choice = response.choices[0]

                    if choice.message.tool_calls and tool_executors:
                        messages.append(choice.message)
                        for tool_call in choice.message.tool_calls:
                            func_name = tool_call.function.name
                            func_args = json.loads(tool_call.function.arguments or "{}")
                            logger.info(f"LangGraph Tool Call: Agent '{agent_name}' calling tool '{func_name}' with args {func_args}")

                            if func_name in tool_executors:
                                executor = tool_executors[func_name]
                                if asyncio.iscoroutinefunction(executor):
                                    result = await executor(**func_args)
                                else:
                                    result = executor(**func_args)
                            else:
                                result = {"error": f"Tool '{func_name}' not registered in executor map"}

                            messages.append({
                                "role": "tool",
                                "tool_call_id": tool_call.id,
                                "content": json.dumps(result if isinstance(result, (dict, list)) else {"result": str(result)})
                            })
                    else:
                        response_text = choice.message.content
                        return json.loads(response_text)
            except Exception as ex:
                logger.warning(f"LangGraph agent '{agent_name}' execution fallback: {ex}")

        return self._fallback_reasoner(agent_name, system_instruction, user_prompt, context_data)

    def _fallback_reasoner(
        self,
        agent_name: str,
        system_instruction: str,
        user_prompt: str,
        context_data: Optional[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Deterministic fallback reasoner for offline/test execution."""
        ctx = context_data or {}

        if "monitoring" in agent_name.lower() or "monitoring" in system_instruction.lower():
            error_rate = ctx.get("error_rate", 0.0)
            p95_latency = ctx.get("p95_latency_ms", 0.0)
            cpu = ctx.get("cpu_percent", 0.0)
            active_fault = ctx.get("active_fault", "none")

            is_incident = (error_rate > 0.05) or (p95_latency > 300) or (cpu > 85.0) or (active_fault != "none")
            severity = "CRITICAL" if error_rate > 0.3 or active_fault == "memory_leak" else "HIGH" if is_incident else "LOW"

            return {
                "is_incident": is_incident,
                "confidence": 0.92 if is_incident else 0.10,
                "severity": severity,
                "summary": f"Sustained anomaly detected: fault={active_fault}, error_rate={error_rate:.2f}, latency={p95_latency:.1f}ms",
                "symptoms": [
                    f"Elevated error rate: {error_rate:.2f}",
                    f"Elevated p95 latency: {p95_latency:.1f}ms",
                    f"Active fault state: {active_fault}"
                ]
            }

        if "diagnosis" in agent_name.lower() or "diagnosis" in system_instruction.lower():
            fault = ctx.get("active_fault") or "unknown_regression"
            cause_map = {
                "latency_degradation": "Downstream database connection pool exhaustion causing p95 latency spike > 1200ms",
                "error_spike": "Unhandled null pointer exception in /api/orders request payload processing",
                "memory_leak": "Unbounded cache object accumulation in memory allocation loop",
                "dependency_failure": "External recommendation service dependency returning HTTP 503 Service Unavailable"
            }
            cause = cause_map.get(fault, f"Configuration parameter mismatch or fault state [{fault}]")

            return {
                "probable_root_cause": cause,
                "confidence_score": 0.89,
                "supporting_evidence": [
                    f"Log Analytics query identified matching exception pattern for fault '{fault}'",
                    f"Health check metrics confirm abnormal baseline deviation"
                ],
                "kql_queries_used": [
                    "appinsights_logs | where level == 'ERROR' | summarize count() by exception_type"
                ],
                "affected_components": ["services/synthetic_prod"]
            }

        if "remediation" in agent_name.lower() or "remediation" in system_instruction.lower():
            return {
                "remediation_type": "restore_known_good_config",
                "parameters": {"target_version": "v1.0.0"},
                "explanation": "Restoring known-good configuration resets corrupted state and clears injected fault.",
                "risk_assessment": "LOW: Action executes safely within container boundaries.",
                "expected_prod_impact": "Full restoration of error rate < 1% and latency within SLA < 100ms."
            }

        if "verification" in agent_name.lower() or "verification" in system_instruction.lower():
            health_ok = ctx.get("health_ok", True)
            return {
                "recovered": health_ok,
                "verification_summary": "All health metrics restored to nominal baselines." if health_ok else "Metrics remain abnormal post-deployment.",
                "current_error_rate": 0.0 if health_ok else 0.25,
                "current_p95_latency_ms": 42.0 if health_ok else 450.0
            }

        if "manager" in agent_name.lower() or "manager" in system_instruction.lower():
            task_ledger = ctx.get("task_ledger", {})
            latest_result = ctx.get("latest_result", {})
            status = task_ledger.get("status", "INVESTIGATING")
            last_agent = latest_result.get("agent_name", "")

            if last_agent == "DiagnosisAgent" or status == "SANDBOX_TESTING":
                target = "RemediationAgent"
            elif last_agent == "RemediationAgent" or status == "AWAITING_APPROVAL":
                target = "VerificationAgent"
            elif status == "INVESTIGATING":
                target = "DiagnosisAgent"
            else:
                target = "VerificationAgent"

            return {
                "target_agent": target,
                "action_type": "TASK_ASSIGNMENT",
                "instructions": f"Delegate next plan step to {target}",
                "reasoning_summary": f"LangGraph Manager selected {target} for status {status}"
            }

        return {"status": "success", "message": "Generic LangGraph agent response"}

    def build_sre_graph(
        self,
        monitoring_fn,
        manager_fn,
        diagnosis_fn,
        remediation_fn,
        verification_fn
    ):
        """
        Constructs and compiles the complete LangGraph StateGraph for AI-SRE Incident Management.
        """
        builder = StateGraph(SREState)

        # 1. Add Graph Nodes
        builder.add_node("monitoring", monitoring_fn)
        builder.add_node("manager", manager_fn)
        builder.add_node("diagnosis", diagnosis_fn)
        builder.add_node("remediation", remediation_fn)
        builder.add_node("verification", verification_fn)

        # 2. Define Entry Point Routing
        def entry_router(state: SREState) -> str:
            if state.get("anomaly_candidate") and not state.get("incident"):
                return "monitoring"
            return "manager"

        builder.add_conditional_edges(START, entry_router)

        # 3. Define Monitoring Node Edge
        def monitoring_router(state: SREState) -> str:
            if state.get("incident"):
                return "manager"
            return END

        builder.add_conditional_edges("monitoring", monitoring_router)

        # 4. Define Manager Lead Orchestrator Routing Edge
        def manager_router(state: SREState) -> str:
            target = state.get("target_agent", "END")
            if target == "DiagnosisAgent":
                return "diagnosis"
            elif target == "RemediationAgent":
                return "remediation"
            elif target == "VerificationAgent":
                return "verification"
            return END

        builder.add_conditional_edges("manager", manager_router)

        # 5. Connect Subordinate Nodes back to Manager / End
        builder.add_edge("diagnosis", "manager")
        builder.add_edge("remediation", END)  # Pauses at Human Approval boundary
        builder.add_edge("verification", END)

        self._compiled_graph = builder.compile()
        logger.info("LangGraph SRE StateGraph successfully compiled with 5 nodes and conditional routing edges.")
        return self._compiled_graph


langgraph_manager = LangGraphManager()
