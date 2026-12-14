"""Pengiriman alert via webhook Slack/Discord. URL webhook dibaca dari environment (secret)."""
from __future__ import annotations

import os

import requests

from src.utils import get_logger

log = get_logger("alerts")

MAX_LEN = 1800  # batas Discord 2000 karakter


def build_message(severity: str, dag_id: str, task_id: str, run_id: str, error: str | None,
                  try_number: int | None = None) -> str:
    lines = [
        f"[{severity}] Pipeline alert",
        f"DAG    : {dag_id}",
        f"Task   : {task_id}",
        f"Run ID : {run_id}",
    ]
    if try_number is not None:
        lines.append(f"Attempt: {try_number}")
    if error:
        lines.append(f"Error  : {error}")
    return "\n".join(lines)[:MAX_LEN]


def _post(url: str, payload: dict, channel: str, timeout: int = 10) -> bool:
    try:
        resp = requests.post(url, json=payload, timeout=timeout)
        resp.raise_for_status()
        return True
    except Exception as exc:  # noqa: BLE001
        # JANGAN log str(exc): pesan error requests memuat URL (secret) webhook.
        log.warning("notification delivery failed (%s): %s", channel, type(exc).__name__)
        return False


def send_alert(message: str) -> dict[str, bool]:
    """Kirim ke kanal yang URL-nya terkonfigurasi. Return {kanal: berhasil?}."""
    result: dict[str, bool] = {}
    slack = os.environ.get("SLACK_WEBHOOK_URL", "").strip()
    discord = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    if slack:
        result["slack"] = _post(slack, {"text": message}, "slack")      # Slack memakai 'text'
    if discord:
        result["discord"] = _post(discord, {"content": message}, "discord")  # Discord memakai 'content'
    if not result:
        log.info("tidak ada webhook terkonfigurasi; alert hanya dicatat di log:\n%s", message)
    return result
