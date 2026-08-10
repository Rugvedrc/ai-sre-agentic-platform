# Security Architecture & Governance Model

## Core Principles
1. **Zero Hardcoded Credentials**: Strictly utilizes `DefaultAzureCredential` across all Azure SDK client initializations.
2. **Tool Boundary Enforcement**:
   - Diagnosis tools: READ ONLY, PROD environment.
   - Sandbox tools: READ/WRITE, SANDBOX environment ONLY.
   - Production remediation tools: WRITE, PROD environment; Requires valid, non-expired, single-use `approval_token`.
3. **Controlled Remediation Catalog**: LLMs are prohibited from generating arbitrary shell scripts or code execution. All actions are dispatched via typed Pydantic tools.
4. **Human Approval Gate**: Production infrastructure modification requires explicit human operator action via the Control Plane REST API.
