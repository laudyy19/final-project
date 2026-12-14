"""Callback Airflow -> alert webhook. Logika kirim ada di src/monitoring/alerts.py."""
from __future__ import annotations

from src.monitoring.alerts import build_message, send_alert


def _format_error(exc) -> str | None:
    if isinstance(exc, BaseException):
        return f"{type(exc).__name__}: {exc}"
    return str(exc) if exc else None


def _extract(context: dict) -> dict:
    ti = context.get("task_instance")
    dag = context.get("dag")
    exc = context.get("exception") or context.get("reason")
    return {
        "dag_id": getattr(ti, "dag_id", None) or getattr(dag, "dag_id", None) or "unknown",
        "task_id": getattr(ti, "task_id", None) or "-",
        "run_id": context.get("run_id") or getattr(ti, "run_id", None) or "unknown",
        "try_number": getattr(ti, "try_number", None),
        "error": _format_error(exc),
    }


def task_failure_callback(context: dict) -> None:
    """Dipanggil saat task GAGAL FINAL (semua retry habis)."""
    send_alert(build_message("ERROR", **_extract(context)))


def task_retry_callback(context: dict) -> None:
    """Dipanggil saat task masuk proses RETRY."""
    send_alert(build_message("WARNING", **_extract(context)))


def dag_failure_callback(context: dict) -> None:
    """Dipanggil saat seluruh Dag Run berstatus failed."""
    info = _extract(context)
    info["task_id"] = "(dag run)"
    send_alert(build_message("CRITICAL", **info))
