"""Incremental audit trail writer ensuring traces persist even during unexpected crashes."""

import datetime
import json
from pathlib import Path
from typing import Any, Optional
from scholarguard.context import RunContext


class TraceWriter:
    """Manages appending and flushing trace data incrementally to disk."""

    def __init__(self, context: RunContext):
        self.context = context
        self.traces_dir = Path(context.settings.paths.traces)
        self.traces_dir.mkdir(parents=True, exist_ok=True)
        self.trace_file = self.traces_dir / f"{context.run_id}.json"

        self.data: dict[str, Any] = {
            "run_id": context.run_id,
            "mode": context.mode,
            "started_at": context.started_at,
            "ended_at": None,
            "status": "running",
            "caps": context.settings.caps.model_dump(),
            "cost_usd": 0.0,
            "inputs": [],
            "halt": None,
        }
        self.current_input_index: Optional[int] = None
        self.flush()

    def flush(self) -> None:
        """Write current in-memory trace to disk using atomic rename."""
        self.data["cost_usd"] = round(self.context.cost_usd, 4)
        temp_file = self.trace_file.with_suffix(".tmp")
        with open(temp_file, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=2)
        temp_file.replace(self.trace_file)

    def start_input(self, path: str, sha256: str) -> None:
        """Begin recording a new document input."""
        input_record = {
            "path": path,
            "sha256": sha256,
            "sanitizer": {"hidden_spans_removed": 0, "control_chars_removed": 0},
            "scan": {"verdict": "clean", "hits": []},
            "extracted": None,
            "verification": None,
            "events": [],
        }
        self.data["inputs"].append(input_record)
        self.current_input_index = len(self.data["inputs"]) - 1
        self.flush()

    def record_sanitizer(self, hidden_spans_removed: int, control_chars_removed: int) -> None:
        if self.current_input_index is not None:
            self.data["inputs"][self.current_input_index]["sanitizer"] = {
                "hidden_spans_removed": hidden_spans_removed,
                "control_chars_removed": control_chars_removed,
            }
            self.flush()

    def record_scan(self, verdict: str, hits: list[str]) -> None:
        if self.current_input_index is not None:
            self.data["inputs"][self.current_input_index]["scan"] = {
                "verdict": verdict,
                "hits": hits,
            }
            self.flush()

    def record_extracted(self, title: str, refs_count: int, claims_count: int) -> None:
        if self.current_input_index is not None:
            self.data["inputs"][self.current_input_index]["extracted"] = {
                "title": title[:100],
                "refs": refs_count,
                "claims": claims_count,
            }
            self.flush()

    def record_verification(self, stats: dict[str, int]) -> None:
        if self.current_input_index is not None:
            self.data["inputs"][self.current_input_index]["verification"] = stats
            self.flush()

    def record_event(self, node: str, action: str, decision: dict[str, Any]) -> None:
        event = {
            "t": datetime.datetime.now(datetime.timezone.utc).strftime("%H:%M:%S"),
            "node": node,
            "action": action,
            "decision": decision,
        }
        if self.current_input_index is not None:
            self.data["inputs"][self.current_input_index]["events"].append(event)
        self.flush()

    def finalize(self, status: str = "done", halt_reason: Optional[str] = None) -> None:
        self.data["ended_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        self.data["status"] = status
        if halt_reason:
            self.data["halt"] = {"reason": halt_reason}
        self.flush()
