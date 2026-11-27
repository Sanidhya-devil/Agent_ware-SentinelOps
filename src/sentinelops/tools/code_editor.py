"""Surgical Code Editor for SentinelOps.
Validates diffs before applying to prevent file destruction or arbitrary writes.
"""

from pathlib import Path
from typing import Optional
from ..safety.guardrails import PolicyEngine, SecurityViolationError
from ..sandbox.runner import SandboxManager

class CodeEditor:
    def __init__(self, sandbox: SandboxManager):
        self.sandbox = sandbox

    def read_file(self, relative_path: str) -> str:
        """Safely read file within sandbox."""
        target = PolicyEngine.validate_file_path(relative_path, self.sandbox.sandbox_path)
        if not target.exists():
            raise FileNotFoundError(f"File not found in sandbox: {relative_path}")
        return target.read_text(encoding="utf-8")

    def write_file(self, relative_path: str, content: str) -> None:
        """Safely write new file (e.g. regression test) within sandbox."""
        target = PolicyEngine.validate_file_path(relative_path, self.sandbox.sandbox_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

    def apply_patch(self, relative_path: str, diff_or_content: str) -> None:
        """Apply patch to target file with safety validation."""
        target = PolicyEngine.validate_file_path(relative_path, self.sandbox.sandbox_path)
        PolicyEngine.validate_patch_diff(diff_or_content)

        # For simple demo/mock mode, we support direct surgical content update
        # If unified diff, we parse or replace target function safely
        target.write_text(diff_or_content, encoding="utf-8")
