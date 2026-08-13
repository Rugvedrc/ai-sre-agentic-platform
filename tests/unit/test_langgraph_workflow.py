import pytest
from datetime import datetime
from agents.manager import MagenticManagerAgent
from models.incident import IncidentEvent, SeverityLevel
from models.telemetry import AnomalyCandidate, TelemetryWindow
from azure_services.langgraph_manager import langgraph_manager, SREState

@pytest.mark.asyncio
async def test_langgraph_manager_registration():
    res = await langgraph_manager.register_agent(
        agent_name="TestLangGraphAgent",
        system_instructions="Test prompt"
    )
    assert res["name"] == "TestLangGraphAgent"
    assert "TestLangGraphAgent" in langgraph_manager._registered_agents

@pytest.mark.asyncio
async def test_langgraph_stategraph_compilation_and_node_execution():
    manager = MagenticManagerAgent()
    await manager.initialize_all_agents()
    
    assert manager.graph is not None

    incident = IncidentEvent(
        incident_id="inc-lg-01",
        correlation_id="corr-lg-01",
        severity=SeverityLevel.HIGH,
        summary="LangGraph graph execution test",
        symptoms=["Latency breach > 1000ms"],
        initial_metrics={"active_fault": "latency_degradation"}
    )

    task_ledger, progress_ledger = manager.initialize_ledgers(incident)

    initial_state: SREState = {
        "incident": incident.model_dump(mode="json"),
        "task_ledger": task_ledger.model_dump(mode="json"),
        "progress_ledger": progress_ledger.model_dump(mode="json"),
        "anomaly_candidate": None,
        "diagnosis_report": None,
        "remediation_result": None,
        "approval_decision": None,
        "resolution_report": None,
        "target_agent": None,
        "current_step": "START",
        "latest_result": None,
        "messages": [],
        "error": None
    }

    # Execute LangGraph graph asynchronously
    final_state = await manager.graph.ainvoke(initial_state)

    assert final_state is not None
    assert final_state.get("diagnosis_report") is not None
    assert final_state.get("remediation_result") is not None
    assert final_state["remediation_result"].get("status") == "approval_submitted"
    assert final_state["task_ledger"]["status"] == "AWAITING_APPROVAL"
