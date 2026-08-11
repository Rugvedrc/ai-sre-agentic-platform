# Enterprise Magentic Agent-to-Agent (A2A) Architecture

## Overview
The **Azure AI-SRE Platform** utilizes a **Magentic Lead Orchestrator Architecture** (inspired by Microsoft AutoGen Magentic-One specifications). The system transitions traditional static procedural flows into a dynamic, event-driven multi-agent ecosystem governed by a **Lead Orchestrator (Manager Agent)**, specialized **Subordinate Agents**, a **Dual-Loop Control Mechanism**, and structured **Azure Service Bus A2A Envelopes**.

---

## Architectural Diagram

```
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
    │ (Anomaly Evaluation)│ (Log Analytics KQL)│                  │(Sandbox Validation)│   │(SLA Audit)       │
    └─────────────────┘   └─────────────────┘                  └─────────────────┘    └──────────────────┘
```

---

## Key Components

### 1. Lead Orchestrator (`MagenticManagerAgent`)
Acts as the central project manager for incident response operations:
- **Task Decomposition**: Breaks complex telemetry anomalies into actionable subtasks.
- **Subordinate Delegation**: Assigns subtasks to domain-specialized agents using A2A message envelopes.
- **Dual-Loop Control**: Separates high-level strategic planning from tactical execution tracking.

### 2. Dual-Loop Control Mechanism

#### A. Outer Loop (Task Ledger)
- **`TaskLedger`**: Stores global incident context, confirmed findings (`facts`), active diagnostic theories (`hypotheses`), ordered plan steps (`plan_steps`), and overall status (`PLANNING`, `INVESTIGATING`, `SANDBOX_TESTING`, `AWAITING_APPROVAL`, `PROD_EXECUTING`, `VERIFYING`, `RESOLVED`, `FAILED`).
- **Dynamic Re-planning**: If the inner loop detects a stall or execution error, the Outer Loop automatically re-evaluates hypotheses and injects fallback recovery steps into the master plan.

#### B. Inner Loop (Progress Ledger & Stall Detection)
- **`ProgressLedger`**: Records history of subtask execution (`entries`), assigned agents, payloads sent, results received, reflection notes, and retry counts.
- **Stall Detection**: Tracks consecutive subtask failures (`stall_count`). When stalls reach threshold (`max_stalls=3`), the inner loop triggers outer loop re-planning.

---

## Enterprise A2A Message Envelope Protocol (`A2AMessage`)

All inter-agent communication is packaged into standardized `A2AMessage` JSON envelopes transported across Azure Service Bus queues (`incidents`, `approvals`).

### Message Types (`A2AMessageType`)
- `TASK_ASSIGNMENT`: Lead Orchestrator -> Subordinate Agent (assigns targeted subtask).
- `TASK_RESULT`: Subordinate Agent -> Lead Orchestrator (returns diagnostic evidence and execution results).
- `TASK_FEEDBACK`: Lead Orchestrator -> Subordinate Agent (requests task retry or expanded search window).
- `PLAN_UPDATE`: Lead Orchestrator -> Audit Log / System (broadcasts Task Ledger updates).
- `APPROVAL_REQUEST`: Lead Orchestrator -> Control Plane (submits signed approval package).
- `RESOLUTION_NOTIFICATION`: Lead Orchestrator -> Discord / Telemetry (emits final SLA audit report).

```json
{
  "message_id": "a2a-7f8e9a1b",
  "sender_agent": "LeadOrchestrator",
  "receiver_agent": "DiagnosisAgent",
  "correlation_id": "corr-inc-88392",
  "timestamp": "2026-08-11T21:55:00Z",
  "message_type": "TASK_ASSIGNMENT",
  "payload_type": "IncidentEvent",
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
1. **`MonitoringAgent`**: Evaluates continuous metric windows and confirms true incidents.
2. **`DiagnosisAgent`**: Executes Log Analytics KQL queries to isolate root cause.
3. **`RemediationAgent`**: Validates candidate patch in isolated Sandbox and creates human approval request.
4. **`VerificationAgent`**: Audits production post-remediation SLA metrics to ensure complete recovery.

---

## Enterprise Benefits
- **Zero Hardcoded Pipelines**: Reasoning and flow logic are dynamically managed by the Lead Orchestrator.
- **Autonomous Stall Recovery**: Built-in stall detection prevents deadlocks during agent failures.
- **Auditable Ledger Traceability**: Complete history of facts, hypotheses, and progress entries for post-mortem analysis.
