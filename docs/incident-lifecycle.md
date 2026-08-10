# End-to-End Incident Lifecycle

```
[Healthy Baseline] ──► [Chaos Injected] ──► [Stream Anomaly Trigger] ──► [Monitoring Agent Incident Created]
                                                                                      │
                                                                                      ▼
[Incident Resolved / Closed] ◄── [Verification Agent] ◄── [Prod Remediated] ◄── [Human Operator Approval] ◄── [Remediation Sandbox Validated] ◄── [Diagnosis Agent RCA]
```

1. **Detection**: Stream processor aggregates rolling window metric samples; passes candidate anomalies to `MonitoringAgent`.
2. **Investigation**: `DiagnosisAgent` uses KQL queries against Log Analytics to isolate root cause.
3. **Sandbox Testing**: `RemediationAgent` applies patch candidate to isolated Sandbox microservice and runs regression tests.
4. **Human Gate**: Payload registered on Service Bus `approvals` queue; Human approves via Control Plane.
5. **Production Execution**: Gated tool executes patch with single-use approval token.
6. **Verification**: `VerificationAgent` monitors post-deployment metrics to confirm health recovery (`CLOSED`).
