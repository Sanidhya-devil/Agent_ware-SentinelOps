"""Unit and integration tests for SentinelOps FastAPI Server."""

from fastapi.testclient import TestClient
from sentinelops.server.app import app
from sentinelops.safety.kill_switch import KillSwitch

client = TestClient(app)

def test_dashboard_endpoint():
    """Verify embedded web dashboard HTML is served at root."""
    response = client.get("/")
    assert response.status_code == 200
    assert "SentinelOps" in response.text
    assert "EMERGENCY KILL SWITCH" in response.text

def test_webhook_ingestion():
    """Verify alert webhook accepts JSON payload."""
    KillSwitch.reset()
    alert_payload = {
        "incident_id": "TEST-INC-99",
        "service_name": "checkout",
        "title": "ZeroDivisionError: test crash",
        "raw_stack_trace": 'File "app.py", line 10\nZeroDivisionError',
        "environment": "production"
    }
    response = client.post("/api/webhook?mode=mock", json=alert_payload)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "accepted"
    assert data["incident_id"] == "TEST-INC-99"

def test_server_kill_switch_lifecycle():
    """Verify remote kill switch API halts operations."""
    KillSwitch.reset()

    # Trigger kill switch via API
    resp_kill = client.post("/api/kill")
    assert resp_kill.status_code == 200
    assert resp_kill.json()["kill_switch"] == "ENGAGED"
    assert KillSwitch.is_triggered() is True

    # New webhooks should now be rejected with 403
    alert_payload = {
        "incident_id": "BLOCKED-01",
        "service_name": "checkout",
        "title": "Blocked alert",
        "raw_stack_trace": "test",
    }
    resp_blocked = client.post("/api/webhook", json=alert_payload)
    assert resp_blocked.status_code == 403
    assert "Kill Switch is active" in resp_blocked.json()["detail"]

    # Reset kill switch via API
    resp_reset = client.post("/api/reset-kill")
    assert resp_reset.status_code == 200
    assert resp_reset.json()["kill_switch"] == "ARMED"
    assert KillSwitch.is_triggered() is False

def test_audit_endpoint():
    """Verify /api/audit returns ledger records."""
    response = client.get("/api/audit")
    assert response.status_code == 200
    data = response.json()
    assert "records" in data
    assert "verified" in data
