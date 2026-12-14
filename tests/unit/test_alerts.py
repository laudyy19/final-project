import importlib.util
from pathlib import Path

from src.monitoring import alerts


def test_build_message_contains_key_fields():
    msg = alerts.build_message("ERROR", "pipeline_olist", "ingest", "run_1", "boom", 2)
    for part in ("pipeline_olist", "ingest", "run_1", "boom", "Attempt: 2"):
        assert part in msg


def test_send_alert_without_webhook_does_not_call_network(monkeypatch):
    monkeypatch.delenv("SLACK_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("DISCORD_WEBHOOK_URL", raising=False)

    def boom(*a, **k):
        raise AssertionError("tidak boleh ada request")

    monkeypatch.setattr(alerts.requests, "post", boom)
    assert alerts.send_alert("halo") == {}


def test_send_alert_payload_keys(monkeypatch):
    calls = []

    class Resp:
        def raise_for_status(self):
            return None

    def fake_post(url, json, timeout):
        calls.append((url, json))
        return Resp()

    monkeypatch.setenv("SLACK_WEBHOOK_URL", "https://example.test/slack")
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", "https://example.test/discord")
    monkeypatch.setattr(alerts.requests, "post", fake_post)
    result = alerts.send_alert("pesan")
    assert result == {"slack": True, "discord": True}
    by_url = dict(calls)
    assert by_url["https://example.test/slack"] == {"text": "pesan"}
    assert by_url["https://example.test/discord"] == {"content": "pesan"}


def test_failed_delivery_does_not_leak_url(monkeypatch, caplog):
    secret = "https://hooks.example.test/SECRET-TOKEN"

    def fail(url, json, timeout):
        raise alerts.requests.ConnectionError(f"cannot reach {url}")

    monkeypatch.setenv("SLACK_WEBHOOK_URL", secret)
    monkeypatch.delenv("DISCORD_WEBHOOK_URL", raising=False)
    monkeypatch.setattr(alerts.requests, "post", fail)
    with caplog.at_level("WARNING"):
        assert alerts.send_alert("x") == {"slack": False}
    assert "SECRET-TOKEN" not in caplog.text
    assert "notification delivery failed" in caplog.text


def test_callback_extracts_context(monkeypatch):
    path = Path(__file__).resolve().parents[2] / "dags" / "notification_utils.py"
    spec = importlib.util.spec_from_file_location("notification_utils", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    sent = []
    monkeypatch.setattr(mod, "send_alert", lambda m: sent.append(m) or {})

    class TI:
        dag_id, task_id, run_id, try_number = "d", "t", "r", 1

    mod.task_failure_callback({"task_instance": TI(), "exception": ValueError("kaboom")})
    mod.task_retry_callback({"task_instance": TI(), "exception": ValueError("retry me")})
    assert "[ERROR]" in sent[0] and "kaboom" in sent[0]
    assert "[WARNING]" in sent[1] and "retry me" in sent[1]
