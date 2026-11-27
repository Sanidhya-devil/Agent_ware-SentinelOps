"""Deterministic Test Runner for SentinelOps.
Runs pytest suites inside sandbox with timeouts and exit code verification.
"""

from typing import Tuple
from ..sandbox.runner import SandboxManager

class TestRunner:
    def __init__(self, sandbox: SandboxManager):
        self.sandbox = sandbox

    def run_pytest(self, test_target: str = "tests/test_remediation.py") -> Tuple[bool, str, str]:
        """Run pytest on the targeted remediation test inside the sandbox. Returns (passed, stdout, stderr)."""
        target_path = self.sandbox.sandbox_path / test_target
        if not target_path.exists():
            # If regression test doesn't exist yet, baseline failure is assumed
            return False, "", f"Target test {test_target} not present (baseline unverified)"

        cmd = f"python -m pytest {test_target} -v --tb=short"
        code, stdout, stderr = self.sandbox.run_command(cmd, timeout=20)
        passed = (code == 0)
        return passed, stdout, stderr
