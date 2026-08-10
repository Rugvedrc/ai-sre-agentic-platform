# System Architecture Documentation

## High-Level Overview
The Azure AI-SRE Platform monitors a continuous synthetic microservice workload using stream processing and multi-agent reasoning powered by Microsoft Foundry (`gpt-5-mini`) and Azure Cloud native components.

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
                                                    Diagnosis Agent
                                                     (KQL Query Tools)
                                                           │
                                                           ▼
                                                    Remediation Agent
                                                           │
                                                    Sandbox Testing
                                                           │
                                                           ▼
                                                 Service Bus (`approvals`)
                                                           │
                                                           ▼
                                               Human Approval Control Plane
                                                           │ (Approved)
                                                           ▼
                                               Production Remediation Tool
                                                           │
                                                           ▼
                                                   Verification Agent
```

## Agent Design
1. **Monitoring Agent**: Receives metric window context; avoids alert fatigue; emits structured `IncidentEvent`.
2. **Diagnosis Agent**: Interrogates Log Analytics via read-only KQL tools (`query_application_logs`, `query_recent_exceptions`); produces `DiagnosisReport`.
3. **Remediation Agent**: Selects candidate patch strictly from authorized tool catalog; applies patch to Sandbox; runs validation suite; submits `ApprovalRequestPayload`.
4. **Verification Agent**: Audits production telemetry post-deployment to confirm health recovery (`CLOSED` vs `ESCALATED`).
