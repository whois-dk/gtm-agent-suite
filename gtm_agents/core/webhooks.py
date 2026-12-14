"""Live webhook & CRM delivery helpers for HubSpot and Clay (zero dependencies)."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any


@dataclass
class WebhookDeliveryResult:
    target: str
    sent: bool
    status_code: int
    message: str


def push_hubspot_note(
    payload: dict[str, Any],
    access_token: str | None = None,
    dry_run: bool = False,
) -> WebhookDeliveryResult:
    """POST a ShadowChampion audit note directly to HubSpot CRM v3 Notes API."""
    token = (access_token or os.getenv("HUBSPOT_ACCESS_TOKEN", "")).strip()
    body = {
        "properties": payload["properties"],
        "associations": payload.get("associations", []),
    }
    if dry_run or not token:
        reason = "dry-run mode" if dry_run else "HUBSPOT_ACCESS_TOKEN not set"
        return WebhookDeliveryResult(
            target="hubspot",
            sent=False,
            status_code=0,
            message=f"Skipped live POST ({reason}); payload validated ({len(json.dumps(body))} bytes).",
        )

    req = urllib.request.Request(
        "https://api.hubapi.com/crm/v3/objects/notes",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return WebhookDeliveryResult("hubspot", True, resp.status, "HubSpot CRM note created.")
    except urllib.error.HTTPError as err:
        return WebhookDeliveryResult("hubspot", False, err.code, err.read().decode("utf-8", errors="replace")[:200])


def push_clay_webhook(
    payload: dict[str, Any],
    webhook_url: str | None = None,
    dry_run: bool = False,
) -> WebhookDeliveryResult:
    """POST ranked SignalArbitrage or LossAutopsy records directly to a Clay table webhook."""
    url = (webhook_url or os.getenv("CLAY_WEBHOOK_URL", "")).strip()
    if dry_run or not url:
        reason = "dry-run mode" if dry_run else "CLAY_WEBHOOK_URL not set"
        return WebhookDeliveryResult(
            target="clay",
            sent=False,
            status_code=0,
            message=f"Skipped live POST ({reason}); payload validated ({payload.get('record_count', 0)} records).",
        )

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return WebhookDeliveryResult("clay", True, resp.status, "Clay webhook batch delivered.")
    except urllib.error.HTTPError as err:
        return WebhookDeliveryResult("clay", False, err.code, err.read().decode("utf-8", errors="replace")[:200])
