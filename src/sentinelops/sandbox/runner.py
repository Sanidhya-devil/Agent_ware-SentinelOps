"""Ephemeral execution sandbox runner for SentinelOps.
Ensures process isolation, timeouts, and child PID registration with KillSwitch.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Dict, Optional, Tuple
from ..config import settings
from ..safety.guardrails import PolicyEngine, SecurityViolationError
from ..safety.kill_switch import KillSwitch, EmergencyHaltException

class SandboxManager:
    def __init__(self, sandbox_path: Optional[Path] = None):
        self.sandbox_path = Path(sandbox_path or settings.sandbox_dir).resolve()
        self.sandbox_path.mkdir(parents=True, exist_ok=True)

    def prepare_sandbox(self, source_repo: Path) -> Path:
        """Create an ephemeral clean copy of the target repository for safe remediation."""
        if self.sandbox_path.exists():
            shutil.rmtree(self.sandbox_path, ignore_errors=True)
        self.sandbox_path.mkdir(parents=True, exist_ok=True)

        # Copy non-hidden source files to sandbox, strictly excluding recursive dirs and agent's own tests
        for item in source_repo.iterdir():
            if item.name.startswith((".", "archive", "venv", "__pycache__")) or item.name in ("workspace", "dist", "build", "traces", "tests", "project", "node_modules"):
                continue
            dest = self.sandbox_path / item.name
            if item.is_dir():
                shutil.copytree(item, dest, dirs_exist_ok=True)
            else:
                shutil.copy2(item, dest)

        # Create clean tests directory inside sandbox for regression tests
        (self.sandbox_path / "tests").mkdir(parents=True, exist_ok=True)

        return self.sandbox_path

    def run_command(
        self,
        command: str,
        timeout: Optional[int] = None,
        extra_env: Optional[Dict[str, str]] = None,
    ) -> Tuple[int, str, str]:
        """Execute a validated shell command inside the sandbox."""
        if KillSwitch.is_triggered():
            raise EmergencyHaltException("Cannot run command: Kill Switch is active.")

        # 1. Gate check via PolicyEngine (enforced in code)
        PolicyEngine.validate_shell_command(command)

        # 2. Build sanitized environment (strip out cloud keys and tokens)
        clean_env = os.environ.copy()
        clean_env["PYTHONPATH"] = f"{self.sandbox_path}{os.pathsep}{clean_env.get('PYTHONPATH', '')}"
        for secret_key in ["AWS_SECRET_ACCESS_KEY", "GITHUB_TOKEN", "SLACK_BOT_TOKEN", "DATABASE_URL"]:
            clean_env.pop(secret_key, None)

        if extra_env:
            clean_env.update(extra_env)

        exec_timeout = timeout or settings.execution_timeout_seconds

        # 3. Launch process with KillSwitch tracking (stdin=DEVNULL prevents hanging)
        try:
            process = subprocess.Popen(
                command,
                cwd=str(self.sandbox_path),
                shell=True,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=clean_env,
            )

            # Register child PID for instant emergency termination
            KillSwitch.register_child_pid(process.pid)

            stdout, stderr = process.communicate(timeout=exec_timeout)
            return process.returncode, stdout, stderr

        except subprocess.TimeoutExpired:
            process.kill()
            raise TimeoutError(f"Command timed out after {exec_timeout} seconds: {command}")
        finally:
            KillSwitch.unregister_child_pid()

    def clean(self) -> None:
        """Tear down ephemeral sandbox."""
        if self.sandbox_path.exists():
            shutil.rmtree(self.sandbox_path, ignore_errors=True)
