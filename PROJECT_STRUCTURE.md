# Directory & File Structure Guide

This document provides a comprehensive description of every directory and file in the **Azure AI-SRE Agentic Platform**.

---

## 📁 Repository Directory Overview

```text
ai-sre-agentic-platform/
├── agents/                  # Microsoft Foundry AI Agent implementations
├── azure_services/          # Real Azure SDK integration clients & identity
├── config/                  # Global Pydantic configuration & environment settings
├── data/                    # Local persistent state storage directory
├── docs/                    # Architecture, security, setup, and lifecycle documentation
├── infrastructure/          # Infrastructure-as-Code (Bicep templates)
├── models/                  # Pydantic data schemas for telemetry, incidents, and A2A
├── orchestration/           # Stream processors, A2A dispatchers, and workflow engines
├── services/                # Microservices (Synthetic Prod, Sandbox, Control Plane API)
├── telemetry/               # Audit loggers and Discord webhook notification dispatchers
├── tests/                   # Unit, integration, chaos, and agent evaluation suites
└── tools/                   # Agent tool execution definitions
```

---

## 📄 Comprehensive File Reference

### 1. Root Files
- **`README.md`**: Minimal overview, architecture diagram, and quick-start commands.
- **`PROJECT_STRUCTURE.md`**: Detailed directory and file reference guide.
- **`pyproject.toml`**: Package dependencies (`fastapi`, `pydantic`, `azure-identity`, `azure-eventhub`, `azure-servicebus`, `azure-monitor-query`, `azure-ai-projects`, `pytest`).
- **`Dockerfile`**: Container definition for microservices.
- **`docker-compose.yml`**: Multi-container stack (Production :8000, Sandbox :8001, Control Plane :8002, Worker).
- **`start_system.py`**: Local launcher for running all microservices and background queue listeners.
- **`run_demo.py`**: End-to-end chaos injection and incident resolution demo script.
- **`.env.example`**: Non-sensitive template for environment variables.
- **`.gitignore`**: Excludes `.env`, Python caches, logs, and database files.

---

### 2. `agents/` (LangGraph AI Agent Implementations)
- **`agents/base.py`**: `BaseAgent` parent class registering agent specs in `LangGraphManager` and recording App Insights timing.
- **`agents/manager.py`**: `MagenticManagerAgent` Lead Orchestrator agent building and executing the LangGraph `StateGraph` workflow with dual-loop control ledgers.
- **`agents/monitoring.py`**: `MonitoringAgent` class evaluating telemetry anomaly windows and producing `IncidentEvent` payloads.
- **`agents/diagnosis.py`**: `DiagnosisAgent` class executing KQL queries and deployment history tools to isolate root cause.
- **`agents/remediation.py`**: `RemediationAgent` class applying candidate patches to Sandbox, running validation suites, and submitting approval requests.
- **`agents/verification.py`**: `VerificationAgent` class auditing post-remediation telemetry and verifying SLA recovery.

---

### 3. `azure_services/` (Azure SDK & LangGraph Integrations)
- **`azure_services/identity.py`**: `DefaultAzureCredential` provider for zero-secret authentication (`az login` / Managed Identity).
- **`azure_services/langgraph_manager.py`**: `LangGraphManager` class managing `StateGraph`, node execution, conditional edge routing, state schema, and agent reasoning.
- **`azure_services/foundry.py`**: OpenAI client initializer connected to project endpoints.
- **`azure_services/foundry_agent_manager.py`**: Legacy agent manager delegating reasoning turns to `LangGraphManager`.
- **`azure_services/event_hubs.py`**: `EventHubTelemetryClient` using `EventHubProducerClient` and `EventHubConsumerClient` with `BlobCheckpointStore`.
- **`azure_services/service_bus.py`**: `ServiceBusClient` managing async message transport over Service Bus queues (`incidents`, `approvals`).
- **`azure_services/log_analytics.py`**: `LogAnalyticsClient` running KQL queries via `azure.monitor.query.aio.LogsQueryClient`.
- **`azure_services/app_insights.py`**: Audit event logger sending telemetry events to Application Insights.
- **`azure_services/storage.py`**: `PersistentStateStore` managing SQLite / Azure Table Storage persistence for incidents, approval decisions, and tokens.

---

### 4. `models/` (Pydantic Data Schemas)
- **`models/telemetry.py`**: `TelemetryEvent`, `TelemetryWindow`, and `AnomalyCandidate` schemas.
- **`models/incident.py`**: `IncidentEvent`, `SeverityLevel`, and `IncidentStatus` schemas.
- **`models/diagnosis.py`**: `DiagnosisReport` and `EvidenceItem` schemas.
- **`models/remediation.py`**: `RemediationStatus` and `ProductionRemediationResult` schemas.
- **`models/approval.py`**: `ApprovalRequestPayload` and `ApprovalDecisionPayload` schemas.
- **`models/a2a.py`**: Standardized `A2AMessage` envelope alongside `TaskLedger`, `ProgressLedger`, `A2AMessageType`, and `ProgressEntry` schemas for Magentic dual-loop communication.

---

### 5. `orchestration/` (Workflows & A2A Protocols)
- **`orchestration/telemetry_processor.py`**: `StreamTelemetryProcessor` sliding window aggregator over telemetry streams.
- **`orchestration/a2a_dispatcher.py`**: `A2ADispatcher` routing structured Magentic A2A message envelopes (`TASK_ASSIGNMENT`, `TASK_RESULT`, `PLAN_UPDATE`) over Service Bus queues.
- **`orchestration/workflow.py`**: `WorkflowOrchestrator` coordinating incident lifecycles via `MagenticManagerAgent`.
- **`orchestration/incident_worker.py`**: `IncidentWorker` background listener consuming Service Bus incident queues.

---

### 6. `services/` (Microservice Implementations)
- **`services/synthetic_prod/app.py`**: Synthetic production FastAPI microservice (port 8000).
- **`services/synthetic_prod/state.py`**: In-memory microservice state manager.
- **`services/synthetic_prod/chaos.py`**: `ChaosEngine` for injecting synthetic failure scenarios (`latency_degradation`, `error_spike`).
- **`services/synthetic_prod/telemetry.py`**: Background telemetry emitter streaming to Event Hubs.
- **`services/sandbox/app.py`**: Isolated Sandbox FastAPI container (port 8001) for candidate patch validation.
- **`services/control_plane/app.py`**: Human Approval Control Plane FastAPI REST API (port 8002).
- **`services/control_plane/routes.py`**: Control Plane routes (`GET /approvals`, `POST /approvals/{id}/approve`, `POST /approvals/{id}/reject`).
- **`services/control_plane/approval_manager.py`**: Server-side approval manager issuing signed single-use tokens.

---

### 7. `tools/` (Agent Tool Definitions)
- **`tools/telemetry.py`**: Telemetry query tool definitions.
- **`tools/logs.py`**: Application log and exception query tool definitions.
- **`tools/deployments.py`**: Deployment history inspection tool definitions.
- **`tools/health.py`**: Microservice health check tool definitions.
- **`tools/sandbox.py`**: Sandbox patch execution and regression testing tool definitions.
- **`tools/approval.py`**: Approval request submission tool definitions.
- **`tools/production.py`**: Security-gated production remediation tool definitions enforcing single-use approval tokens.

---

### 8. `telemetry/`, `docs/` & `tests/`
- **`telemetry/discord_notifier.py`**: Rich embed Discord notification sender.
- **`docs/A2A_MAGENTIC_ARCHITECTURE.md`**: Architectural specification of Magentic Lead Orchestrator dual-loop architecture.
- **`docs/LANGGRAPH_ARCHITECTURE.md`**: Detailed specification of LangGraph StateGraph engine, node execution, state schema, and conditional edge routing.
- **`tests/chaos/test_failure_scenarios.py`**: End-to-end chaos acceptance tests.
- **`tests/integration/test_telemetry_flow.py`**: Integration tests for stream processing.
- **`tests/unit/test_agents.py`**: Unit tests for subordinate agent reasoning.
- **`tests/unit/test_langgraph_workflow.py`**: Unit tests for LangGraph StateGraph workflow execution and state transitions.
- **`tests/unit/test_magentic_a2a.py`**: Unit tests for Lead Orchestrator dual-loop task/progress ledgers and stall detection.
- **`tests/unit/test_chaos.py`**: Chaos Engine fault injection tests.
- **`tests/unit/test_tools.py`**: Security gate and tool execution unit tests.
- **`tests/evaluation/test_agent_evaluation.py`**: Automated Agent Evaluation benchmark suite measuring MTTR, 0% false positives, and diagnosis precision.

