# Enterprise Autonomous Azure AI-SRE Platform

An enterprise-grade Autonomous Site Reliability Engineering (SRE) system built with **Microsoft Azure** and **Microsoft Foundry**.

---

## 💡 What It Does

This platform continuously monitors production microservices 24/7. When an abnormal failure or latency spike occurs, an autonomous team of AI Agents investigates the issue using real telemetry and logs, tests candidate fixes in a sandbox container, requests human operator approval, and applies the approved fix safely to production.

```text
Synthetic Production Telemetry Stream
                 │ (Anomaly Trigger)
                 ▼
          MonitoringAgent
                 │ (A2A Task Assignment)
                 ▼
    ┌─────────────────────────────────────────┐
    │  Lead Orchestrator (Manager Agent)      │
    │  - Outer Loop: Task Ledger & Master Plan│
    │  - Inner Loop: Progress Ledger & Stalls │
    └────────────────────┬────────────────────┘
                         │
        ┌────────────────┼────────────────┐
        ▼                ▼                ▼
 DiagnosisAgent   RemediationAgent  VerificationAgent
(Log Analytics KQL) (Sandbox Patch)  (SLA Audit)
                         │
                         ▼
        Human Approval Gate ──► Discord Alert + Control Plane API
                         │ (Approved Token)
                         ▼
        Production Remediation ──► Verified Recovery
```

---

## 🛠️ Key Features

- **Magentic Lead Orchestrator Architecture**: Inspired by Microsoft Magentic-One specifications, featuring a **Lead Orchestrator Manager Agent** (`MagenticManagerAgent`) managing subordinate agents.
- **Dual-Loop Control Mechanism**:
  - **Outer Loop (Task Ledger)**: Maintains high-level facts, hypotheses, master plan, and dynamic re-planning on subtask stalls.
  - **Inner Loop (Progress Ledger)**: Tracks subordinate subtask execution, performs stall detection (`stall_count`), and records agent reflections.
- **Real-Time Telemetry Streaming**: Streaming metrics ingested via **Azure Event Hubs**.
- **Microsoft Foundry Persistent Agents**: 5 persistent agents (`LeadOrchestrator`, `MonitoringAgent`, `DiagnosisAgent`, `RemediationAgent`, `VerificationAgent`) registered directly in **Microsoft Foundry**.
- **Enterprise Agent-to-Agent (A2A) Protocol**: Structured inter-agent message envelopes (`TASK_ASSIGNMENT`, `TASK_RESULT`, `PLAN_UPDATE`, `RESOLUTION_NOTIFICATION`) routed over **Azure Service Bus**.
- **Log Analytics & KQL Queries**: Automated log investigation executed using `LogsQueryClient`.
- **Isolated Sandbox Execution**: Remediation patches are validated in an isolated sandbox environment before human review.
- **Human-in-the-Loop Security Gate**: Production changes strictly require a signed, single-use approval token.
- **Zero-Secret Identity**: Authenticated via `DefaultAzureCredential` and Azure Managed Identity (`az login`).
- **Discord Alerts**: Real-time notifications for new approval requests, human decisions, and incident closures.

---

## 🚀 Quick Start

### 1. Install Dependencies
```bash
pip install -e .
```

### 2. Configure Azure Environment
Authenticate to Azure:
```bash
az login
```

Create a `.env` file (copied from `.env.example`):
```env
AZURE_RESOURCE_GROUP=ai-sre-rg
FOUNDRY_PROJECT_ENDPOINT=https://ai-sre-core.services.ai.azure.com/api/projects/ai-sre
FOUNDRY_MODEL_DEPLOYMENT=gpt-5-mini
EVENT_HUB_NAMESPACE=ai-sre-events.servicebus.windows.net
SERVICE_BUS_NAMESPACE=ai-sre-bus.servicebus.windows.net
LOG_ANALYTICS_WORKSPACE_ID=your-workspace-id
DISCORD_WEBHOOK_URL=your-discord-webhook-url
```

### 3. Run Test Suite
```bash
python -m pytest tests/
```

### 4. Start Local System Stack
```bash
python start_system.py
```

### 5. Run Interactive End-to-End Demo
```bash
python run_demo.py --interactive
```

---

## 🏛️ Project Architecture

| Component | Technology | Role |
| :--- | :--- | :--- |
| **Synthetic Production** | FastAPI / Uvicorn (Port 8000) | Simulates production traffic and chaos fault scenarios |
| **Stream Processing** | Azure Event Hubs | Aggregates sliding window metric streams |
| **Agent Reasoning** | Microsoft Foundry (`gpt-5-mini`) | Autonomous diagnosis, remediation, and verification reasoning |
| **Queue / A2A Router** | Azure Service Bus | Asynchronous agent-to-agent message transport |
| **Isolated Sandbox** | FastAPI (Port 8001) | Isolated container for testing candidate patches |
| **Control Plane API** | FastAPI (Port 8002) | REST API for human operator approval/rejection |
| **Observability** | Azure Log Analytics & App Insights | Distributed tracing, KQL queries, and audit logs |
