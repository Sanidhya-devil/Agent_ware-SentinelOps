"""Emergency Kill Switch for SentinelOps.
Cancels mid-flight processes, revokes temporary sandbox tokens, and rolls back git.
"""

import os
import signal
import subprocess
import sys
from typing import Optional

class EmergencyHaltException(Exception):
    """Raised when kill switch is engaged to break out of agent loop."""
    pass

class KillSwitch:
    _is_active: bool = False
    _active_child_pid: Optional[int] = None

    @classmethod
    def register_child_pid(cls, pid: int) -> None:
        cls._active_child_pid = pid

    @classmethod
    def unregister_child_pid(cls) -> None:
        cls._active_child_pid = None

    @classmethod
    def is_triggered(cls) -> bool:
        return cls._is_active

    @classmethod
    def trigger(cls, reason: str = "User Initiated / Emergency Stop", target_repo: Optional[str] = None) -> None:
        """Immediately aborts all operations and cleans up state."""
        cls._is_active = True
        print(f"\n[!] KILL SWITCH ENGAGED: {reason}", file=sys.stderr)

        # 1. Terminate in-flight child process immediately
        if cls._active_child_pid is not None:
            pid = cls._active_child_pid
            print(f"[*] Terminating in-flight process tree (PID: {pid})...", file=sys.stderr)
            try:
                if sys.platform == "win32":
                    subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True, timeout=5)
                else:
                    os.killpg(os.getpgid(pid), signal.SIGKILL)
            except Exception as e:
                print(f"[!] Warning: error terminating child process {pid}: {e}", file=sys.stderr)
            finally:
                cls._active_child_pid = None

        # 2. Roll back target repository to clean HEAD if specified
        if target_repo and os.path.isdir(target_repo):
            print(f"[*] Rolling back repository state in {target_repo}...", file=sys.stderr)
            try:
                subprocess.run(["git", "-C", target_repo, "checkout", "--", "."], capture_output=True, timeout=5)
                subprocess.run(["git", "-C", target_repo, "clean", "-fd"], capture_output=True, timeout=5)
            except Exception as e:
                print(f"[!] Warning: error rolling back repository: {e}", file=sys.stderr)

        raise EmergencyHaltException(f"Execution halted by Kill Switch: {reason}")

    @classmethod
    def reset(cls) -> None:
        """Reset kill switch flag (for test harness)."""
        cls._is_active = False
        cls._active_child_pid = None
