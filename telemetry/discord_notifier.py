import logging
import httpx
from datetime import datetime
from typing import Dict, Any, Optional
from config.settings import settings
from models.approval import ApprovalRequestPayload, ApprovalDecisionPayload
from models.incident import IncidentResolutionReport

logger = logging.getLogger("ai_sre.telemetry.discord_notifier")

class DiscordNotifier:
    """
    Discord Webhook Notifier for human approval requests, operator decisions, and production verification results.
    """
    def __init__(self):
        self.webhook_url = settings.DISCORD_WEBHOOK_URL

    async def send_embed(self, title: str, description: str, color: int, fields: list[Dict[str, Any]]) -> bool:
        payload = {
            "username": "Azure AI-SRE Sentinel",
            "avatar_url": "https://raw.githubusercontent.com/microsoft/fluentui-system-icons/master/assets/Shield/SVG/ic_fluent_shield_24_filled.svg",
            "embeds": [
                {
                    "title": title,
                    "description": description,
                    "color": color,
                    "fields": fields,
                    "footer": {
                        "text": "Enterprise Azure AI-SRE System • Managed Identity Auth"
                    },
                    "timestamp": datetime.utcnow().isoformat()
                }
            ]
        }

        if not self.webhook_url or "your-webhook-id" in self.webhook_url:
            logger.info(f"[DISCORD NOTIFICATION DISPATCHED (LOG ONLY)] Title='{title}' | Fields={len(fields)}")
            return True

        try:
            async with httpx.AsyncClient(timeout=4.0) as client:
                resp = await client.post(self.webhook_url, json=payload)
                if resp.status_code in [200, 204]:
                    logger.info(f"Discord Webhook notification delivered: '{title}'")
                    return True
                else:
                    logger.warning(f"Discord Webhook returned status {resp.status_code}: {resp.text}")
                    return False
        except Exception as e:
            logger.error(f"Failed to post notification to Discord Webhook: {e}")
            return False

    async def notify_approval_requested(self, req: ApprovalRequestPayload) -> bool:
        """Discord Alert: New Human Approval Request Pending."""
        fields = [
            {"name": "🚨 Incident ID", "value": req.incident_id, "inline": True},
            {"name": "⚡ Severity", "value": req.severity.value, "inline": True},
            {"name": "🎯 Confidence Score", "value": f"{req.confidence * 100:.1f}%", "inline": True},
            {"name": "🔍 Diagnosed Root Cause", "value": req.root_cause_summary, "inline": False},
            {"name": "🛠 Proposed Remediation", "value": f"`{req.proposed_remediation.get('remediation_type')}`", "inline": True},
            {"name": "🧪 Sandbox Validation Proof", "value": f"Passed: {req.sandbox_validation.tests_passed} | Failed: {req.sandbox_validation.tests_failed}", "inline": True},
            {"name": "🛡 Risk Assessment", "value": req.risk_assessment, "inline": False},
            {"name": "📋 Control Plane API Action Required", "value": f"POST `{settings.CONTROL_PLANE_URL}/approvals/{req.approval_id}/approve`\nPOST `{settings.CONTROL_PLANE_URL}/approvals/{req.approval_id}/reject`", "inline": False}
        ]
        
        # 0xF1C40F = Gold / Amber
        return await self.send_embed(
            title=f"⚠️ Human Approval Required: Incident {req.incident_id}",
            description="Remediation Agent has successfully tested candidate fix in isolated Sandbox. Explicit human approval is required for production deployment.",
            color=0xF1C40F,
            fields=fields
        )

    async def notify_approval_decision(self, decision: ApprovalDecisionPayload) -> bool:
        """Discord Alert: Operator Approved or Rejected Remediation."""
        if decision.approved:
            color = 0x2ECC71  # Green
            title = f"✅ Remediation APPROVED: Incident {decision.incident_id}"
            desc = f"Operator `{decision.approver}` approved production remediation. Issued single-use approval token."
        else:
            color = 0xE74C3C  # Red
            title = f"❌ Remediation REJECTED: Incident {decision.incident_id}"
            desc = f"Operator `{decision.approver}` rejected proposed remediation. Production remains untouched."

        fields = [
            {"name": "Incident ID", "value": decision.incident_id, "inline": True},
            {"name": "Approver", "value": decision.approver, "inline": True},
            {"name": "Comments", "value": decision.comments or "No comments provided", "inline": False}
        ]
        if decision.approval_token:
            fields.append({"name": "Single-Use Approval Token", "value": f"`{decision.approval_token[:20]}...`", "inline": False})

        return await self.send_embed(
            title=title,
            description=desc,
            color=color,
            fields=fields
        )

    async def notify_verification_result(self, report: IncidentResolutionReport) -> bool:
        """Discord Alert: Post-Remediation Verification Output."""
        is_closed = report.post_verification_successful
        color = 0x3498DB if is_closed else 0x9B59B6  # Blue vs Purple

        title = f"🎉 Incident CLOSED: {report.incident_id}" if is_closed else f"🚨 Incident ESCALATED: {report.incident_id}"
        desc = "Post-remediation production health verification passed!" if is_closed else "Post-remediation health telemetry failed nominal baselines. Escalating to engineering on-call."

        fields = [
            {"name": "Incident ID", "value": report.incident_id, "inline": True},
            {"name": "Final Status", "value": report.final_status.value, "inline": True},
            {"name": "Applied Remediation", "value": f"`{report.remediation_type}`", "inline": True},
            {"name": "Root Cause", "value": report.root_cause_summary, "inline": False},
            {"name": "Audit Summary", "value": "\n".join(f"• {line}" for line in report.audit_summary), "inline": False}
        ]

        return await self.send_embed(
            title=title,
            description=desc,
            color=color,
            fields=fields
        )

discord_notifier = DiscordNotifier()
