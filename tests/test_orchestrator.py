"""End-to-end integration test for SentinelOps Autonomous Orchestrator."""

from pathlib import Path
from sentinelops.orchestrator.state_machine import SentinelStateMachine
from sentinelops.safety.audit import AuditLedger
from sentinelops.sandbox.runner import SandboxManager
from sentinelops.schema import IncidentAlert

def test_full_remediation_cycle_mock(tmp_path):
    """Verify end-to-end incident remediation in mock mode."""
    # Create mock target repo
    repo_dir = tmp_path / "mock_repo"
    repo_dir.mkdir()
    app_dir = repo_dir / "app"
    app_dir.mkdir()
    metrics_file = app_dir / "metrics.py"
    metrics_file.write_text(
        "def calculate_error_rate(errors: int, total_requests: int) -> float:\n"
        "    return (errors / total_requests) * 100.0\n",
        encoding="utf-8"
    )

    # Initialize a valid Git repo in repo_dir
    import subprocess
    subprocess.run(["git", "init"], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "TestUser"], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run(["git", "add", "-A"], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "initial"], cwd=str(repo_dir), check=True, capture_output=True)

    ledger_path = tmp_path / "traces" / "test_audit.jsonl"
    ledger = AuditLedger(ledger_path)
    sandbox = SandboxManager(tmp_path / "sandbox")

    orchestrator = SentinelStateMachine(
        audit_ledger=ledger,
        sandbox=sandbox,
        mock_mode=True,
    )

    alert = IncidentAlert(
        incident_id="TEST-001",
        service_name="metrics-service",
        title="ZeroDivisionError: division by zero in calculate_error_rate()",
        raw_stack_trace='File "app/metrics.py", line 2, in calculate_error_rate\nreturn (errors / total_requests) * 100.0\nZeroDivisionError: division by zero',
    )

    result = orchestrator.run_remediation(alert, repo_dir)
    assert result["status"] == "COMPLETED"
    assert result["incident_id"] == "TEST-001"
    assert result["steps"] >= 5

    # Check audit ledger integrity
    ok, msg = ledger.verify_integrity()
    assert ok is True
    assert "100% cryptographic integrity" in msg
