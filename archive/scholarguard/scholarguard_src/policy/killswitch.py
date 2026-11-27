"""Emergency kill switch coordination across all pipeline components."""

from pathlib import Path
from typing import Optional
from scholarguard.context import RunContext


class KillSwitch:
    """Coordinates graceful and immediate halting of the agent."""

    def __init__(self, context: RunContext):
        self.context = context
        self.stop_file = Path("workspace/STOP")

    def check_kill_signals(self) -> tuple[bool, Optional[str]]:
        """Check programmatic stop flag or physical emergency stop file."""
        if self.context.should_stop():
            return True, self.context.halt_reason

        # Physical stop file check (useful for external scripts or UI buttons)
        if self.stop_file.exists():
            reason = "Emergency STOP file detected in workspace"
            self.context.trip_killswitch(reason)
            return True, reason

        return False, None

    def trigger_stop(self, reason: str = "Operator requested stop") -> None:
        """Manually trip the kill switch."""
        self.context.trip_killswitch(reason)
