# 🕸️ LangGraph Architecture Specification: Enterprise Autonomous AI-SRE Platform

## 1. Overview & Architectural Shift

The Autonomous Azure AI-SRE Platform has migrated from legacy custom agent loops to **LangGraph StateGraph Engine**.

This architectural migration provides:
- **Type-Safe Graph State (`SREState`)**: Explicit typed state tracking across all nodes (incidents, dual ledgers, telemetry candidates, diagnosis reports, remediation payloads, and resolution audits).
- **Explicit Directed Graph (`StateGraph`)**: Graph edges clearly govern state transitions between specialized agent nodes.
- **Dynamic Conditional Edge Routing**: Lead Orchestrator LLM decisions dictate state flow across `monitoring`, `manager`, `diagnosis`, `remediation`, and `verification` graph nodes.
- **Dual-Loop Ledgers & Stall Recovery**: Seamlessly maintains outer loop (`TaskLedger`) master plans and inner loop (`ProgressLedger`) stall counts. If subtask stall thresholds (3 stalls) are hit, outer loop re-planning injects recovery fallback steps directly into the graph state.

---

## 2. LangGraph State Schema (`SREState`)

```python
class SREState(TypedDict):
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
```

---

## 3. LangGraph StateGraph Execution Flow

```text
                           ┌──────────────────────────────┐
                           │          START               │
                           └──────────────┬───────────────┘
                                          │
                                          ▼ (entry_router)
                            ┌────────────────────────────┐
                            │      monitoring_node       │
                            └─────────────┬──────────────┘
                                          │
                                          ▼ (monitoring_router)
┌────────────────────────────────────────────────────────────────────────────────────┐
│                                manager_node                                        │
│  - Evaluates TaskLedger (Outer Loop) & ProgressLedger (Inner Loop)                 │
│  - Stall Detector: if stall_count >= 3 -> Outer Loop Fallback Step Injection       │
│  - Selects next target_agent: DiagnosisAgent, RemediationAgent, VerificationAgent  │
└──────┬──────────────────────────────────┬───────────────────────────────────┬──────┘
       │                                  │                                   │
       ▼ (target == DiagnosisAgent)       ▼ (target == RemediationAgent)      ▼ (target == VerificationAgent)
┌──────────────┐                   ┌──────────────┐                    ┌──────────────┐
│  diagnosis   │                   │ remediation  │                    │ verification │
└──────┬───────┘                   └──────┬───────┘                    └──────┬───────┘
       │                                  │                                   │
       ▼                                  ▼ (Human Approval Boundary)         ▼
  (to manager)                           END                                 END
```

---

## 4. Specialized Graph Node Roles

| Graph Node | Primary Agent | Key Responsibilities |
| :--- | :--- | :--- |
| **`monitoring`** | `MonitoringAgent` | Interrogates real-time metric baselines (`query_metrics`, `inspect_service_health`) to distinguish transient noise from sustained production incidents. |
| **`manager`** | `MagenticManagerAgent` | Lead Orchestrator node. Manages dual ledgers, evaluates subtask progress, detects stalls, dynamically routes to subordinate nodes, and injects fallback steps on stalls. |
| **`diagnosis`** | `DiagnosisAgent` | Executes log analytics exception queries (`query_application_logs`, `query_dependency_failures`, `inspect_recent_deployments`), identifies root cause, and generates `DiagnosisReport`. |
| **`remediation`** | `RemediationAgent` | Applies candidate fix to isolated Sandbox container, runs regression test suite (`run_sandbox_validation`), and registers `ApprovalRequest` in Control Plane. |
| **`verification`** | `VerificationAgent` | Audits post-remediation SLA telemetry (`verify_production_health`), confirming latency < 200ms and error rate < 2%, emitting `IncidentResolutionReport`. |

---

## 5. Security & Safety Boundaries

1. **Sandbox Pre-Testing**: Every candidate fix synthesized by `remediation_node` is tested against an isolated container sandbox before human approval is requested.
2. **Gated Human Approval Gate**: LangGraph workflow pauses at the `remediation` boundary until human operator authorization is received.
3. **Single-Use Cryptographic Approval Tokens**: Production patch execution strictly requires valid `appr-token-*` verification with single-use enforcement.
