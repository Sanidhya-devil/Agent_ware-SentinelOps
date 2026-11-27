"""Deterministic Test Runner for SentinelOps.
Runs pytest suites inside sandbox with timeouts and exit code verification.
"""

from typing import Tuple
from ..sandbox.runner import SandboxManager

class TestRunner:
    def __init__(self, sandbox: SandboxManager):
        self.sandbox = sandbox

    def run_pytest(self, test_target: str = "tests/") -> Tuple[bool, str, str]:
        """Run pytest on the given target in the sandbox. Returns (passed, stdout, stderr)."""
        cmd = f"python -m pytest {test_target} -v --tb=short"
        code, stdout, stderr = self.sandbox.run_command(cmd)
        passed = (code == 0)
        return passed, stdout, stderr
