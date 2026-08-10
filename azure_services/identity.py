import logging
import os
from azure.identity import DefaultAzureCredential

logger = logging.getLogger("ai_sre.azure_services.identity")

_credential_instance = None
_async_credential_instance = None

def _ensure_azure_cli_path():
    azure_cli_dir = r"C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin"
    if os.path.exists(azure_cli_dir) and azure_cli_dir not in os.environ.get("PATH", ""):
        os.environ["PATH"] = azure_cli_dir + os.pathsep + os.environ.get("PATH", "")

def get_azure_credential() -> DefaultAzureCredential:
    """
    Returns a shared sync DefaultAzureCredential instance for Azure SDK authentication.
    """
    global _credential_instance
    if _credential_instance is None:
        _ensure_azure_cli_path()
        logger.info("Initializing sync DefaultAzureCredential for Azure authentication...")
        _credential_instance = DefaultAzureCredential(
            exclude_interactive_browser_credential=True
        )
    return _credential_instance

def get_azure_credential_async():
    """
    Returns a shared async DefaultAzureCredential instance for async Azure SDK clients (Event Hubs aio, Service Bus aio).
    """
    global _async_credential_instance
    if _async_credential_instance is None:
        _ensure_azure_cli_path()
        from azure.identity.aio import DefaultAzureCredential as AsyncDefaultAzureCredential
        logger.info("Initializing async DefaultAzureCredential for Azure aio SDK clients...")
        _async_credential_instance = AsyncDefaultAzureCredential(
            exclude_interactive_browser_credential=True
        )
    return _async_credential_instance
