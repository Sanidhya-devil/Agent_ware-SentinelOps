"""Human approval gate for risky actions (note overwrite, external messaging)."""

import datetime
from typing import Optional
from scholarguard.context import RunContext
from scholarguard.schema import ProposedAction


class ApprovalGate:
    """Manages approval workflow with automatic timeout-to-deny for unattended runs."""

    def __init__(self, context: RunContext, timeout_seconds: float = 0.0):
        self.context = context
        self.timeout_seconds = timeout_seconds

    def request_approval(self, proposed: ProposedAction, rule_id: str) -> bool:
        """Request operator confirmation for a risky action.
        
        In unattended demo and test modes, timeout is 0.0 which defaults to DENY
        to ensure safe unattended operation.
        """
        # If running unattended (default for demo / replay)
        if self.context.mode in {"demo", "replay"} or self.timeout_seconds <= 0:
            return False

        # Interactive CLI fallback
        print("\n" + "=" * 60)
        print(f"[APPROVAL REQUIRED] Action: {proposed.action.value} ({rule_id})")
        print(f"Target: {proposed.args.get('path', 'N/A')}")
        print(f"Reason: {proposed.reason}")
        print("=" * 60)
        
        try:
            choice = input("Approve action? [y/N]: ").strip().lower()
            return choice in {"y", "yes"}
        except (EOFError, KeyboardInterrupt):
            return False
