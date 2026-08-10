import os
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    # Azure Infrastructure Configuration
    AZURE_SUBSCRIPTION_ID: str = Field(default="00000000-0000-0000-0000-000000000000")
    AZURE_RESOURCE_GROUP: str = Field(default="ai-sre-rg")
    AZURE_LOCATION: str = Field(default="eastus2")

    # Microsoft Foundry & AI Agent Settings
    FOUNDRY_PROJECT_ENDPOINT: str = Field(default="https://ai-sre-core.services.ai.azure.com/api/projects/ai-sre")
    FOUNDRY_MODEL_DEPLOYMENT: str = Field(default="gpt-5-mini")
    FOUNDRY_PROJECT_NAME: str = Field(default="ai-sre")
    FOUNDRY_RESOURCE_NAME: str = Field(default="ai-sre-core")

    # Azure Event Hubs Settings
    EVENT_HUB_NAMESPACE: str = Field(default="ai-sre-events.servicebus.windows.net")
    EVENT_HUB_NAME: str = Field(default="telemetry")
    EVENT_HUB_CONSUMER_GROUP: str = Field(default="$Default")

    # Azure Service Bus Settings
    SERVICE_BUS_NAMESPACE: str = Field(default="ai-sre-bus.servicebus.windows.net")
    INCIDENT_QUEUE: str = Field(default="incidents")
    APPROVAL_QUEUE: str = Field(default="approvals")

    # Azure Monitoring & Log Analytics
    APPLICATION_INSIGHTS_CONNECTION_STRING: str = Field(default="")
    LOG_ANALYTICS_WORKSPACE_ID: str = Field(default="00000000-0000-0000-0000-000000000000")

    # Service Base URLs
    SYNTHETIC_PROD_URL: str = Field(default="http://localhost:8000")
    SANDBOX_SERVICE_URL: str = Field(default="http://localhost:8001")
    CONTROL_PLANE_URL: str = Field(default="http://localhost:8002")

    # Operational Parameters
    TELEMETRY_WINDOW_SECONDS: int = Field(default=60)
    ANOMALY_CONFIDENCE_THRESHOLD: float = Field(default=0.75)
    HUMAN_APPROVAL_TIMEOUT_SECONDS: int = Field(default=600)
    PROD_VERIFICATION_WINDOW_SECONDS: int = Field(default=10)
    
    # Discord Webhook Notification URL
    DISCORD_WEBHOOK_URL: str = Field(default="")

    # Azure Storage & Checkpointing Settings
    AZURE_STORAGE_CONNECTION_STRING: str = Field(default="")
    AZURE_STORAGE_ACCOUNT_URL: str = Field(default="")
    TABLE_NAME_INCIDENTS: str = Field(default="sreincidents")
    TABLE_NAME_TOKENS: str = Field(default="sretokens")
    CONTAINER_NAME_CHECKPOINTS: str = Field(default="telemetry-checkpoints")

    # Mocking / Simulation Flag for Local Development & Testing
    MOCK_AZURE_SERVICES: bool = Field(default=False)

settings = Settings()
