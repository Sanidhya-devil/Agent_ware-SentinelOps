"""Tests for SentinelOps Cryptographic SHA-256 Audit Ledger."""

import json
from pathlib import Path
from sentinelops.safety.audit import AuditLedger
from sentinelops.schema import AgentState

def test_audit_ledger_integrity(tmp_path):
    """Verify that a generated audit log passes SHA-256 chain verification."""
    ledger_file = tmp_path / "test_ledger.jsonl"
    ledger = AuditLedger(ledger_file)

    ledger.record_event("evt_1", AgentState.IDLE, "Started agent", cost_usd=0.001)
    ledger.record_event("evt_2", AgentState.QUARANTINING, "Quarantine passed", cost_usd=0.001)
    ledger.record_event("evt_3", AgentState.COMPLETED, "Remediation verified", cost_usd=0.002)

    ok, msg = ledger.verify_integrity()
    assert ok is True
    assert "100% cryptographic integrity" in msg

def test_audit_ledger_detects_tampering(tmp_path):
    """Verify that tampering with an audit record breaks verification."""
    ledger_file = tmp_path / "tampered_ledger.jsonl"
    ledger = AuditLedger(ledger_file)

    ledger.record_event("evt_1", AgentState.IDLE, "Started agent")
    ledger.record_event("evt_2", AgentState.COMPLETED, "Completed")

    # Tamper with the first line in the file
    lines = ledger_file.read_text(encoding="utf-8").splitlines()
    record_1 = json.loads(lines[0])
    record_1["action"] = "TAMPERED_ACTION"
    lines[0] = json.dumps(record_1)
    ledger_file.write_text("\n".join(lines) + "\n", encoding="utf-8")

    ok, msg = ledger.verify_integrity()
    assert ok is False
    assert "Hash mismatch" in msg or "Broken chain" in msg
