# End-to-End Incident Lifecycle

```
[Healthy Baseline] ──► [Chaos Injected] ──► [Stream Anomaly Trigger] ──► [Monitoring Agent Incident Created]
                                                                                      │
                                                                                      ▼
                                                                       ┌──────────────────────────────┐
                                                                       │  Lead Orchestrator (Manager) │
                                                                       │ - Outer Loop: Task Ledger    │
                                                                       │ - Inner Loop: Progress Ledger│
                                                                       └──────────────┬───────────────┘
                                                                                      │
[Incident Resolved / Closed] ◄── [Verification Agent] ◄── [Prod Remediated] ◄── [Human Operator Approval] ◄── [Sandbox Remediation] ◄── [Diagnosis Agent RCA]
```

1. **Detection**: Stream processor aggregates rolling window metric samples; passes candidate anomalies to `MonitoringAgent`, which dispatches a Magentic `TASK_ASSIGNMENT` to `LeadOrchestrator`.
2. **Dynamic Task Initialization (Outer Loop)**: `LeadOrchestrator` (`MagenticManagerAgent`) creates initial `TaskLedger` (facts, hypotheses, master plan) and `ProgressLedger`.
3. **Subtask Investigation (Inner Loop)**: `LeadOrchestrator` assigns subtask to `DiagnosisAgent`. `DiagnosisAgent` uses KQL queries against Log Analytics to isolate root cause and returns `TASK_RESULT`. `LeadOrchestrator` reflects on progress and updates Task Ledger.
4. **Sandbox Testing (Inner Loop)**: `LeadOrchestrator` assigns subtask to `RemediationAgent`. `RemediationAgent` applies patch candidate to isolated Sandbox microservice, runs regression tests, and submits approval payload.
5. **Human Gate**: Payload registered on Service Bus `approvals` queue; Lead Orchestrator sets Task Ledger status to `AWAITING_APPROVAL`. Human approves via Control Plane.
6. **Production Execution**: Gated tool executes patch with single-use approval token.
7. **Verification Audit**: `LeadOrchestrator` assigns subtask to `VerificationAgent` to monitor post-deployment metrics and confirm SLA health recovery (`CLOSED`).

