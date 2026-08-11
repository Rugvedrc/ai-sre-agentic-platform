# System Architecture Documentation

## High-Level Overview
The **Azure AI-SRE Platform** monitors continuous synthetic microservice workloads using stream processing and an enterprise **Magentic Dual-Loop Lead Orchestrator Architecture** powered by Microsoft Foundry (`gpt-5-mini`) and Azure Cloud native components.

```
Synthetic Prod Service  ──► Azure Event Hubs  ──► Telemetry Stream Processor
                                                           │
                                                           ▼
                                                    Monitoring Agent
                                                           │
                                                           ▼
                                              Service Bus (`incidents`)
                                                           │
                                                           ▼
                                            ┌─────────────────────────────┐
                                            │ Lead Orchestrator (Manager) │
                                            │  [ MagenticManagerAgent ]   │
                                            │ - Task Ledger (Outer Loop)  │
                                            │ - Progress Ledger (Inner)   │
                                            └──────────────┬──────────────┘
                                                           │
                  ┌────────────────────────────────────────┼────────────────────────────────────────┐
                  ▼                                        ▼                                        ▼
           Diagnosis Agent                         Remediation Agent                        Verification Agent
         (Log Analytics KQL)                     (Sandbox Validation)                           (SLA Audit)
                  │                                        │                                        │
                  └────────────────────────────────────────┼────────────────────────────────────────┘
                                                           │
                                                           ▼
                                                Service Bus (`approvals`)
                                                           │
                                                           ▼
                                              Human Approval Control Plane
                                                           │ (Approved)
                                                           ▼
                                              Production Remediation Tool
```

## Magentic Multi-Agent Design
1. **Lead Orchestrator (`MagenticManagerAgent`)**: Lead Project Manager Agent implementing Magentic dual-loop control. Decomposes tasks into subtasks, maintains outer Task Ledger (facts, hypotheses, master plan), tracks inner Progress Ledger, performs stall detection, and dynamically adjusts execution plans.
2. **Monitoring Agent**: Receives metric window context; avoids alert fatigue; emits structured `IncidentEvent` via A2A protocol.
3. **Diagnosis Agent**: Interrogates Log Analytics via read-only KQL tools (`query_application_logs`, `query_recent_exceptions`); produces `DiagnosisReport` returned to Lead Orchestrator via `TASK_RESULT` A2A envelope.
4. **Remediation Agent**: Selects candidate patch from catalog; applies patch to Sandbox; runs validation suite; submits `ApprovalRequestPayload`.
5. **Verification Agent**: Audits production telemetry post-deployment to confirm SLA health recovery (`CLOSED` vs `ESCALATED`).
