"""Cryptographic SHA-256 Chained Audit Ledger for SentinelOps.
Logs every action, prompt, output, cost, and decision into an immutable JSONL file.
Allows judges to replay and verify historical runs offline.
"""

import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from ..schema import AgentState, AuditRecord

class AuditLedger:
    def __init__(self, ledger_path: Path, append_existing: bool = True):
        self.ledger_path = Path(ledger_path)
        self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
        self.records: List[AuditRecord] = []
        self._last_hash = "0" * 64
        self._sequence = 0
        self._cumulative_cost = 0.0

        # If file exists and append_existing is True, recover last hash and sequence
        if append_existing and self.ledger_path.exists():
            try:
                with open(self.ledger_path, "r", encoding="utf-8") as f:
                    lines = [line.strip() for line in f if line.strip()]
                    if lines:
                        last_record = json.loads(lines[-1])
                        self._last_hash = last_record.get("record_hash", "0" * 64)
                        self._sequence = last_record.get("sequence", 0)
                        self._cumulative_cost = last_record.get("cumulative_cost_usd", 0.0)
            except Exception:
                pass
        elif not append_existing and self.ledger_path.exists():
            self.ledger_path.unlink()

    def record_event(
        self,
        event_id: str,
        state: AgentState,
        action: Optional[str] = None,
        parameters: Optional[Dict[str, Any]] = None,
        result_summary: Optional[str] = None,
        cost_usd: float = 0.0,
    ) -> AuditRecord:
        """Create and append an immutable, cryptographically chained audit record."""
        self._sequence += 1
        self._cumulative_cost += cost_usd
        timestamp = datetime.utcnow().isoformat() + "Z"

        # Construct hash payload
        payload = {
            "sequence": self._sequence,
            "event_id": event_id,
            "timestamp": timestamp,
            "state": state.value,
            "action": action,
            "parameters": parameters,
            "result_summary": result_summary,
            "cost_usd": cost_usd,
            "cumulative_cost_usd": self._cumulative_cost,
            "prev_hash": self._last_hash,
        }

        serialized = json.dumps(payload, sort_keys=True)
        current_hash = hashlib.sha256(serialized.encode("utf-8")).hexdigest()

        record = AuditRecord(
            sequence=self._sequence,
            event_id=event_id,
            timestamp=timestamp,
            state=state,
            action=action,
            parameters=parameters,
            result_summary=result_summary,
            cost_usd=cost_usd,
            cumulative_cost_usd=self._cumulative_cost,
            prev_hash=self._last_hash,
            record_hash=current_hash,
        )

        self.records.append(record)
        self._last_hash = current_hash

        # Append to JSONL file
        with open(self.ledger_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record.model_dump(), sort_keys=True) + "\n")

        return record

    def verify_integrity(self) -> Tuple[bool, str]:
        """Verifies the SHA-256 chain of the entire audit log."""
        if not self.ledger_path.exists():
            return True, "Empty log"

        expected_prev = "0" * 64
        with open(self.ledger_path, "r", encoding="utf-8") as f:
            for line_no, line in enumerate(f, start=1):
                if not line.strip():
                    continue
                data = json.loads(line)
                actual_hash = data.get("record_hash")
                prev_hash = data.get("prev_hash")

                if prev_hash != expected_prev:
                    return False, f"Broken chain at line {line_no}: expected prev_hash {expected_prev}, got {prev_hash}"

                # Recompute hash
                check_payload = {
                    "sequence": data["sequence"],
                    "event_id": data["event_id"],
                    "timestamp": data["timestamp"],
                    "state": data["state"],
                    "action": data["action"],
                    "parameters": data["parameters"],
                    "result_summary": data["result_summary"],
                    "cost_usd": data["cost_usd"],
                    "cumulative_cost_usd": data["cumulative_cost_usd"],
                    "prev_hash": prev_hash,
                }
                computed_hash = hashlib.sha256(json.dumps(check_payload, sort_keys=True).encode("utf-8")).hexdigest()
                if computed_hash != actual_hash:
                    return False, f"Hash mismatch at line {line_no}: computed {computed_hash}, stored {actual_hash}"

                expected_prev = actual_hash

        return True, "Audit log verified: 100% cryptographic integrity"

Tuple_Verified = tuple[bool, str]
