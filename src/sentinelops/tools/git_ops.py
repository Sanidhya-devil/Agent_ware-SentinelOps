"""Scoped Git Operations for SentinelOps.
Strictly separates Read inspection from Write branch/commit actions.
"""

from pathlib import Path
from typing import Optional, Tuple
from ..safety.guardrails import PolicyEngine
from ..sandbox.runner import SandboxManager

class GitOperations:
    def __init__(self, sandbox: SandboxManager):
        self.sandbox = sandbox

    def get_status(self) -> Tuple[int, str]:
        """Read-only: inspect working directory state."""
        code, out, err = self.sandbox.run_command("git status --short")
        return code, out or err

    def get_diff(self) -> Tuple[int, str]:
        """Read-only: inspect uncommitted changes."""
        code, out, err = self.sandbox.run_command("git diff")
        return code, out or err

    def create_fix_branch(self, branch_name: str) -> Tuple[int, str]:
        """Write-gated: create a dedicated fix branch."""
        # Sanitize branch name
        safe_branch = branch_name.replace(" ", "-").replace(";", "")
        cmd = f"git checkout -b {safe_branch}"
        code, out, err = self.sandbox.run_command(cmd)
        return code, out or err

    def commit_fix(self, message: str) -> Tuple[int, str]:
        """Write-gated: commit the verified patch."""
        # Escape quotes in commit message
        safe_msg = message.replace('"', '\\"')
        self.sandbox.run_command("git add -A")
        code, out, err = self.sandbox.run_command(f'git commit -m "{safe_msg}"')
        return code, out or err
