# Enterprise Magentic Agent-to-Agent (A2A) Architecture

## Overview
The **Azure AI-SRE Platform** utilizes a **Magentic Lead Orchestrator Architecture** (inspired by Microsoft AutoGen Magentic-One specifications). The system operates as a dynamic, event-driven multi-agent ecosystem governed by a **Lead Orchestrator (Manager Agent)**, specialized **Subordinate Agents**, a **Dual-Loop Control Mechanism**, and structured **Azure Service Bus A2A Envelopes**.

---

## Architectural Specification

```text
                       ┌─────────────────────────────────────────────────────────────┐
                       │               Lead Orchestrator (Manager Agent)             │
                       │                 [ MagenticManagerAgent ]                    │
                       │                                                             │
                       │  ┌─────────────────────────┐   ┌─────────────────────────┐  │
                       │  │       Outer Loop        │   │       Inner Loop        │  │
                       │  │      (Task Ledger)      │   │    (Progress Ledger)   │  │
                       │  │ - Master Plan Steps     │   │ - Subtask Assignments   │  │
                       │  │ - Dynamic Re-planning   │   │ - Stall Detection       │  │
                       │  │ - Hypotheses & Facts    │   │ - Agent Reflection      │  │
                       │  └─────────────────────────┘   └─────────────────────────┘  │
                       └──────────────────────────────┬──────────────────────────────┘
                                                      │
                       Structured A2A Messages        │ (TASK_ASSIGNMENT / TASK_RESULT)
                       Azure Service Bus Queues       │
             ┌──────────────────────┬─────────────────┴──────────────────┬──────────────────────┐
             ▼                      ▼                                    ▼                      ▼
    ┌─────────────────┐   ┌─────────────────┐                  ┌─────────────────┐    ┌──────────────────┐
    │ MonitoringAgent │   │ DiagnosisAgent  │                  │RemediationAgent │    │VerificationAgent │
    │ (Anomaly Eval)  │   │(Log Analytics KQL)                 │(Sandbox Test)   │    │(SLA Audit)       │
    └─────────────────┘   └─────────────────┘                  └─────────────────┘    └──────────────────┘
```

---

## Key Technical Upgrades

### 1. Queue-Driven A2A Control Plane
Inter-agent execution is event-driven over Azure Service Bus queues (`incidents`, `approvals`, `agent_tasks`).
- Receiving a `TASK_ASSIGNMENT` A2A message over Service Bus triggers subordinate agent execution asynchronously.
- Subordinate agents reply with a `TASK_RESULT` A2A message over Service Bus back to `MagenticManagerAgent`.

### 2. Autonomous Dynamic LLM Agent Delegation (No Hardcoded Flow)
The Lead Orchestrator (`MagenticManagerAgent`) does NOT follow any hardcoded execution path. On every turn within the **LangGraph StateGraph**:
- The Manager queries the LLM with current `TaskLedger` facts, active hypotheses, master plan steps, and `ProgressLedger` entries.
- The LLM's dynamic output (`target_agent`) dictates which agent node receives the next A2A message over Service Bus and executes next in the `StateGraph`.
- Dynamic decisions enable fallback routing, extra evidence requests from `MonitoringAgent`, log interrogation by `DiagnosisAgent`, sandbox pre-testing by `RemediationAgent`, or post-remediation SLA audit by `VerificationAgent`.

### 3. LangGraph StateGraph Typed State Orchestration
- State transitions are managed by `LangGraphManager` using a typed `SREState` dictionary.
- Node execution is completely decoupled and asynchronous, preserving enterprise scalability and auditability across Service Bus message boundaries.

### 3. Native OpenAI Function Tool Calling
Agents do not rely on hardcoded Python calls. Tool function schemas (`query_application_logs`, `query_metrics`, `apply_sandbox_remediation`, `verify_production_health`) are passed to Azure OpenAI `chat.completions.create(tools=...)`.
- If the LLM returns `tool_calls`, `foundry_agent_manager` executes the registered Python function dynamically, appends `role: "tool"` responses, and continues multi-turn reasoning.

### 4. Dual-Loop Control Mechanism
- **Outer Loop (`TaskLedger`)**: Tracks global incident status, confirmed findings (`facts`), active theories (`hypotheses`), and plan steps (`plan_steps`).
- **Inner Loop (`ProgressLedger`)**: Records subtask progress (`entries`), agent reflection notes, and consecutive subtask stalls (`stall_count`).
- **Stall Recovery**: Triggered when `stall_count >= max_stalls` (3), injecting fallback steps into the master plan.

---

## Enterprise A2A Message Envelope Protocol (`A2AMessage`)

All inter-agent communication is packaged into standardized `A2AMessage` JSON envelopes transported across Azure Service Bus queues (`incidents`, `approvals`).

```json
{
  "message_id": "a2a-7f8e9a1b",
  "sender_agent": "MagenticManagerAgent",
  "receiver_agent": "DiagnosisAgent",
  "correlation_id": "corr-inc-88392",
  "timestamp": "2026-08-12T15:20:00Z",
  "message_type": "TASK_ASSIGNMENT",
  "payload_type": "IncidentEvent",
  "target_queue": "incidents",
  "payload": {
    "incident_id": "inc-88392",
    "severity": "HIGH",
    "summary": "Elevated error rate spike"
  },
  "task_ledger": {
    "incident_id": "inc-88392",
    "status": "INVESTIGATING",
    "plan_steps": ["Step 1: KQL Diagnosis", "Step 2: Sandbox Remediation"]
  },
  "progress_ledger": {
    "incident_id": "inc-88392",
    "stall_count": 0,
    "entries": []
  }
}
```

---

## Subordinate Agents Catalog
1. **`MonitoringAgent`**: Evaluates continuous metric windows and confirms true incidents using `query_metrics` and `inspect_service_health`.
2. **`DiagnosisAgent`**: Executes Log Analytics KQL queries using `query_application_logs` and `inspect_recent_deployments` to isolate root cause.
3. **`RemediationAgent`**: Validates candidate patch in isolated Sandbox via `apply_sandbox_remediation` and creates human approval request via `submit_approval_request`.
4. **`VerificationAgent`**: Audits production post-remediation SLA metrics via `verify_production_health` to ensure complete recovery.

