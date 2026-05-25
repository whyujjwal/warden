"""Slack incoming webhook notifications for approval requests."""

import httpx

from warden.config import settings


async def notify_approval_requested(
    *,
    approval_id: str,
    action_type: str,
    action_payload: dict,
    approvers: list[str],
    expires_at: str,
    inbox_url: str | None = None,
) -> None:
    webhook = settings.slack_webhook_url
    if not webhook:
        return

    approver_text = ", ".join(approvers) or "any approver"
    payload_text = "\n".join(f"• {k}: {v}" for k, v in action_payload.items()) or "—"
    dashboard = inbox_url or f"{settings.api_public_url.replace(':8000', ':3000')}/inbox"

    blocks = [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": "⚠️ Warden — Approval Required"},
        },
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Action:*\n`{action_type}`"},
                {"type": "mrkdwn", "text": f"*Approvers:*\n{approver_text}"},
                {"type": "mrkdwn", "text": f"*Expires:*\n{expires_at}"},
                {"type": "mrkdwn", "text": f"*ID:*\n`{approval_id[:8]}…`"},
            ],
        },
        {"type": "section", "text": {"type": "mrkdwn", "text": f"*Payload:*\n{payload_text}"}},
        {
            "type": "actions",
            "elements": [
                {
                    "type": "button",
                    "text": {"type": "plain_text", "text": "Open Inbox"},
                    "url": dashboard,
                    "style": "primary",
                }
            ],
        },
    ]

    async with httpx.AsyncClient() as client:
        await client.post(webhook, json={"blocks": blocks}, timeout=10.0)
