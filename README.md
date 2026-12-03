# AI SRE Agentic Platform: Multi-Agent Incident Management with LangGraph and Azure

<!-- overview -->
**An AI SRE (site reliability engineering) platform in Python** that detects incidents, finds the root cause, tests a fix in a sandbox, and waits for human approval before changing the target service. Built with LangGraph, Azure AI Foundry, Service Bus, Event Hubs and OpenAI function calling. The included demo runs against a synthetic production service.

<!-- /overview -->

An enterprise-grade, event-driven **Autonomous Site Reliability Engineering (AI-SRE) Platform** powered by **LangGraph StateGraph Engine**, **Microsoft Azure**, **Azure Service Bus**, and **OpenAI Function Calling**.

Inspired by Microsoft AutoGen Magentic-One specifications and built on **LangGraph**, this system continuously monitors production microservices 24/7, detects anomalous failures, dynamically delegates tasks across a typed `StateGraph` of specialized AI SRE agent nodes (`MonitoringAgent`, `DiagnosisAgent`, `RemediationAgent`, `VerificationAgent`), validates candidate fixes in isolated sandbox containers, and enforces strict human-in-the-loop approval gates before production execution.

---

## 🏛️ System Architecture Overview

```text
               ┌────────────────────────────────────────────────────────┐
               │         Event Hubs Stream Telemetry Ingestion          │
               └───────────────────────────┬────────────────────────────┘
                                           │
                                           ▼
                                ┌──────────────────────┐
                                │ Stream Processor     │ (Breach Score >= 0.4)
                                └──────────┬───────────┘
                                           │
                                           ▼
                                ┌──────────────────────┐
                                │   MonitoringAgent    │ (Evaluates Baseline Context)
                                └──────────┬───────────┘
                                           │ (A2A TASK_ASSIGNMENT)
                                           ▼
                                ┌──────────────────────┐
                                │ Azure Service Bus    │
                                │   (INCIDENT_QUEUE)   │
                                └──────────┬───────────┘
                                           │
                                           ▼
                                ┌──────────────────────┐
                                │   IncidentWorker     │
                                └──────────┬───────────┘
                                           │
                                           ▼
                    ┌─────────────────────────────────────────────┐
                    │       MagenticManagerAgent (Lead)           │
                    │  - Outer Loop: TaskLedger (Facts/Plan)      │
                    │  - Inner Loop: ProgressLedger (Stalls)      │
                    │  - Dynamic LLM Target Agent Decision        │
                    └───────┬─────────────────────────────┬───────┘
                            │                             │
    (A2A TASK_ASSIGNMENT)   │                             │   (A2A TASK_ASSIGNMENT)
                            ▼                             ▼
                 ┌────────────────────┐        ┌────────────────────┐
                 │   DiagnosisAgent   │        │  RemediationAgent  │
                 │(KQL/Logs/Tool Loop)│        │ (Sandbox/Test Loop)│
                 └──────────┬─────────┘        └──────────┬─────────┘
                            │                             │
       (A2A TASK_RESULT)    │                             │   (A2A TASK_RESULT)
                            └──────────────┬──────────────┘
                                           │
                                           ▼
                                ┌──────────────────────┐
                                │ Human Approval Gate  │ ──► Control Plane API / Discord
                                └──────────┬───────────┘
                                           │ (Single-Use Token: appr-token-*)
                                           ▼
                                ┌──────────────────────┐
                                │ Production Patch     │ (Catalog Constrained)
                                └──────────┬───────────┘
                                           │
                                           ▼
                                ┌──────────────────────┐
                                │  VerificationAgent   │ (Independent Post-SLA Audit)
                                └──────────────────────┘
```

---

## ⚡ Architectural Core Highlights

### 1. Genuine Agent-to-Agent (A2A) Message-Driven Control Plane
Inter-agent communication executes asynchronously over **Azure Service Bus queues** (`incidents`, `approvals`, `agent_tasks`).
- Every message is wrapped in a standardized `A2AMessage` envelope containing `message_id`, `correlation_id`, `sender_agent`, `receiver_agent`, `message_type`, `payload`, `task_ledger`, and `progress_ledger`.
- Subordinate agents receive `TASK_ASSIGNMENT` events over Service Bus and reply with `TASK_RESULT` events to drive state transitions.

### 2. Autonomous Dynamic Agent Delegation
The Lead Orchestrator (`MagenticManagerAgent`) does NOT follow a hardcoded Python loop. On every turn:
- The Manager queries the LLM with current `TaskLedger` facts and `ProgressLedger` entries.
- The LLM's dynamic output (`target_agent`) dictates which agent receives the next A2A `TASK_ASSIGNMENT` message.
- The Manager can dynamically select `DiagnosisAgent`, request additional evidence from `MonitoringAgent`, route to `RemediationAgent`, or trigger dynamic replanning.

### 3. Native OpenAI Function Tool Calling
Agents do not rely on Python pre-fetching. Tool schemas (`query_application_logs`, `query_metrics`, `apply_sandbox_remediation`, `verify_production_health`) are registered as native OpenAI Function Tools.
- During execution turn, if the LLM emits a `tool_calls` request, `foundry_agent_manager` executes the target Python tool dynamically, appends `role: "tool"` responses to the conversation, and allows the model to continue multi-turn reasoning.

### 4. Magentic Dual-Loop Control Engine
- **Outer Loop (`TaskLedger`)**: Tracks high-level facts, hypotheses, master plan steps, and global status.
- **Inner Loop (`ProgressLedger`)**: Records subtask action logs, reflection notes, and consecutive stall counts (`stall_count`).
- **Stall Recovery**: If 3 consecutive subtask failures occur, Outer Loop re-planning injects fallback recovery steps into the master plan.

### 5. Enterprise Safety Architecture
- **Isolated Sandbox Pre-Validation**: Candidate remediation patches are applied and regression-tested in an isolated container sandbox (`services/sandbox`) before approval submission.
- **Gated Human Approval**: Production execution strictly requires explicit authorization from the Control Plane (`services/control_plane`).
- **Cryptographic Single-Use Tokens**: Approvals issue signed tokens (`appr-token-*`). Token consumption is tracked in `PersistentStateStore` (SQLite/Azure Table) and memory. Attempted token reuse is blocked with `PermissionError`.
- **Authorized Remediation Catalog**: Production execution is constrained to authorized operations (`restore_known_good_config`, `clear_cache`, `toggle_circuit_breaker`, `restart_service`).

---

## 🛠️ Specialized AI SRE Agent Roster

| Agent Name | Microsoft Foundry Spec | Primary Tools | Role Description |
| :--- | :--- | :--- | :--- |
| **MagenticManagerAgent** | Lead Orchestrator | A2A Dispatcher, Dual Ledgers | Governs master plan, evaluates task progress, detects stalls, and dynamically delegates subtasks to subordinate agents over A2A. |
| **MonitoringAgent** | Stream Evaluator | `query_metrics`, `inspect_service_health` | Interrogates real-time metric baselines to distinguish transient noise from true sustained production incidents. |
| **DiagnosisAgent** | Root Cause Investigator | `query_application_logs`, `query_dependency_failures`, `inspect_recent_deployments` | Executes KQL log queries against Azure Log Analytics to isolate exception patterns and software regressions. |
| **RemediationAgent** | Patch Synthesizer | `apply_sandbox_remediation`, `run_sandbox_validation`, `submit_approval_request` | Synthesizes candidate patches, applies fix to Sandbox container, runs validation suite, and submits Approval Request to Control Plane. |
| **VerificationAgent** | SLA Health Auditor | `verify_production_health` | Conducts independent post-remediation telemetry audits to verify recovery to SLA baselines (<2% error rate, <200ms latency). |

---

## 🚀 Quickstart & Setup Guide

### 1. Repository Setup & Dependencies
Clone the repository and install editable dependencies:
```bash
git clone https://github.com/Rugvedrc/ai-sre-agentic-platform.git
cd ai-sre-agentic-platform
pip install -e .
```

### 2. Azure Authentication & Configuration
Authenticate to Azure CLI:
```bash
az login
```

Configure `.env` file (copied from `.env.example`):
```env
AZURE_RESOURCE_GROUP=ai-sre-rg
AZURE_LOCATION=eastus2
FOUNDRY_PROJECT_ENDPOINT=https://ai-sre-core.services.ai.azure.com/api/projects/ai-sre
FOUNDRY_MODEL_DEPLOYMENT=gpt-5-mini
EVENT_HUB_NAMESPACE=ai-sre-events.servicebus.windows.net
SERVICE_BUS_NAMESPACE=ai-sre-bus.servicebus.windows.net
LOG_ANALYTICS_WORKSPACE_ID=your-workspace-id
DISCORD_WEBHOOK_URL=your-discord-webhook-url
MOCK_AZURE_SERVICES=false
```

### 3. Run Automated Test Suite
Execute unit and integration tests:
```bash
python -m pytest tests/unit/
```

### 4. Launch Local Microservice Stack
Start all background services (Synthetic Production on :8000, Sandbox Container on :8001, Control Plane on :8002, Service Bus Worker):
```bash
python start_system.py
```

### 5. Execute Interactive End-to-End Demo
Inject a synthetic failure scenario and walk through the autonomous resolution flow:
```bash
python run_demo.py --interactive --fault latency_degradation
```

---

## 📋 End-to-End Incident Resolution Flow

1. **Failure Injection**: Chaos engine injects 1150ms latency spike in `synthetic_prod` microservice.
2. **Stream Processing**: `StreamTelemetryProcessor` detects sliding window anomaly (breach score = 1.20).
3. **Monitoring Evaluation**: `MonitoringAgent` confirms sustained incident `inc-XXXXXX` and dispatches A2A message to `INCIDENT_QUEUE`.
4. **Dynamic Delegation**: `MagenticManagerAgent` receives event, evaluates dual ledgers, selects `DiagnosisAgent`.
5. **KQL Log Investigation**: `DiagnosisAgent` executes KQL queries against Log Analytics and identifies root cause.
6. **Sandbox Pre-Testing**: `RemediationAgent` applies candidate patch to Sandbox container (`:8001`) and executes automated regression suite.
7. **Human Approval Gate**: Sandbox proof passes; `submit_approval_request` registers pending request in Control Plane (`:8002`) and sends Discord alert.
8. **Operator Decision**: Operator approves via REST API (`POST /approvals/{id}/approve`). Single-use token `appr-token-*` is issued.
9. **Production Execution**: Production tool validates token, verifies non-consumption, checks catalog authorization, and applies fix.
10. **Post-SLA Audit**: `VerificationAgent` audits production telemetry post-fix and emits `RESOLUTION_NOTIFICATION` closing the incident.

---

## 📄 License & Contact

Distributed under the MIT License. See `LICENSE` for details.
- **Author**: Rugved (<https://github.com/Rugvedrc>)
- **Repository**: [Rugvedrc/ai-sre-agentic-platform](https://github.com/Rugvedrc/ai-sre-agentic-platform)

## FAQ

### What is an AI SRE agent?

A software agent that performs incident-response work: checking telemetry, diagnosing root cause, proposing a fix and verifying recovery.

### Does it change production without permission?

No. Remediation requires human approval with a single-use token and is limited to an authorised catalogue of operations.

### Which agents are included?

A Magentic-style manager plus monitoring, diagnosis, remediation and verification agents.

### Is there a mock mode for Azure?

`MOCK_AZURE_SERVICES` is available in the configuration. See [docs/setup.md](docs/setup.md).

## Author

Built by **[Rugved Rajesh Chandekar](https://rugved.me/)** ([@Rugvedrc](https://github.com/Rugvedrc)), AI/ML and backend engineer in Bengaluru, India.

[Website](https://rugved.me/) · [LinkedIn](https://linkedin.com/in/rugvedchandekar) · [Google Scholar](https://scholar.google.co.in/citations?user=ujRXbHoAAAAJ&hl=en) · [ORCID](https://orcid.org/0009-0009-4584-0541)
