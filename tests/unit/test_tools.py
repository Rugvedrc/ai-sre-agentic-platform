import pytest
from tools.sandbox import apply_sandbox_remediation
from tools.production import apply_approved_production_remediation

@pytest.mark.asyncio
async def test_sandbox_tool_catalog_enforcement():
    # Attempting unauthorized remediation operation must fail immediately
    with pytest.raises(ValueError, match="not in catalog"):
        await apply_sandbox_remediation(
            remediation_type="delete_database_table",
            parameters={}
        )

@pytest.mark.asyncio
async def test_production_tool_security_gate():
    # Attempting production remediation without valid token must raise PermissionError
    with pytest.raises(PermissionError, match="Invalid or missing approval token"):
        await apply_approved_production_remediation(
            approval_token="invalid-token-123",
            incident_id="inc-sec-01",
            remediation_type="restore_known_good_config",
            parameters={"target_version": "v1.0.0"}
        )
