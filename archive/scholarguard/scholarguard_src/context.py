"""Runtime context tracking budgets, retries, action history, and emergency halt flags."""

import datetime
from collections import deque
import json
from typing import Optional, Any
from scholarguard.config import Settings
from scholarguard.schema import Action


class RunContext:
    """Explicit execution context passed through all pipeline stages."""

    def __init__(self, run_id: str, settings: Settings):
        self.run_id = run_id
        self.settings = settings
        self.mode = settings.mode
        self.started_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
        self.ended_at: Optional[str] = None
        
        # Safety counters & state
        self.cost_usd: float = 0.0
        self.retries_left: int = settings.caps.max_retries
        self.total_actions: int = 0
        self.stop_flag: bool = False
        self.halt_reason: Optional[str] = None

        # Loop detector history: bounded queue of serialized action signatures
        self.action_history: deque[str] = deque(maxlen=settings.caps.loop_window)

        # Current input metadata
        self.current_input_path: Optional[str] = None
        self.current_input_sha256: Optional[str] = None

    def add_cost(self, cost: float) -> None:
        """Add dollar cost incurred by an LLM call or API, checking budget cap."""
        self.cost_usd += cost
        if self.cost_usd > self.settings.caps.max_cost_usd:
            self.trip_killswitch(f"Cost cap exceeded: ${self.cost_usd:.4f} > ${self.settings.caps.max_cost_usd:.2f}")

    def decrement_retry(self) -> int:
        """Decrement retry counter and trip killswitch if exhausted."""
        self.retries_left -= 1
        if self.retries_left < 0:
            self.trip_killswitch("Maximum retries cap exhausted")
        return self.retries_left

    def reset_retries(self) -> None:
        """Reset retry counter for a new input."""
        self.retries_left = self.settings.caps.max_retries

    def record_action(self, action: Action, args: dict[str, Any]) -> None:
        """Record an executed action and monitor for cyclic repetitions."""
        self.total_actions += 1
        if self.total_actions > self.settings.caps.max_actions_per_run:
            self.trip_killswitch(f"Max actions cap exceeded: {self.total_actions} > {self.settings.caps.max_actions_per_run}")
            return

        # Canonical signature for loop detection
        canonical = f"{action.value}:{json.dumps(args, sort_keys=True)}"
        self.action_history.append(canonical)

        # Check if entire window contains identical action + args
        if len(self.action_history) == self.settings.caps.loop_window:
            if len(set(self.action_history)) == 1:
                self.trip_killswitch(f"Action loop detected: {action.value} repeated {self.settings.caps.loop_window} times")

    def trip_killswitch(self, reason: str) -> None:
        """Trigger emergency stop."""
        self.stop_flag = True
        if not self.halt_reason:
            self.halt_reason = reason

    def should_stop(self) -> bool:
        """Check whether execution must halt immediately."""
        return self.stop_flag
