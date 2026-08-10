# Setup and Local Operations Guide

## Prerequisites
- Python 3.10+
- Azure CLI (`az login`)
- Docker & Docker Compose (optional for local container execution)

## Installation Steps
1. Clone repository and install dependencies:
   ```bash
   pip install -e .
   ```
2. Copy environment template:
   ```bash
   cp .env.example .env
   ```
3. Authenticate with Azure CLI:
   ```bash
   az login
   ```

## Running Services locally
- **Synthetic Production Service**: `uvicorn services.synthetic_prod.app:app --port 8000`
- **Sandbox Service**: `uvicorn services.sandbox.app:app --port 8001`
- **Human Approval Control Plane**: `uvicorn services.control_plane.app:app --port 8002`

## Executing Automated Tests
```bash
pytest tests/
```
