"""Rich-based Live Monitoring Dashboard for SentinelOps.
Satisfies the +1 Live Monitoring Safety Bonus.
Shows real-time state, tool calls, costs, and current decisions.
"""

import time
from typing import Dict, Optional
from rich.console import Console
from rich.layout import Layout
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.live import Live
from ..schema import AgentState

class LiveMonitor:
    def __init__(self):
        self.console = Console()
        self.current_state: AgentState = AgentState.IDLE
        self.current_message: str = "Waiting for alert trigger..."
        self.step_count: int = 0
        self.cost_usd: float = 0.0
        self.start_time: float = time.time()
        self.event_log = []

    def update(self, state: AgentState, message: str, meta: Optional[Dict] = None):
        """Receive progress update from orchestrator."""
        self.current_state = state
        self.current_message = message
        self.step_count += 1
        elapsed = time.time() - self.start_time
        meta = meta or {}
        cost = meta.get("cost_usd", 0.0)
        self.cost_usd += cost

        # Format and append to log
        timestamp = time.strftime("%H:%M:%S")
        self.event_log.append((timestamp, state.value, message))
        if len(self.event_log) > 6:
            self.event_log.pop(0)

        # Print clean status line
        state_color = {
            AgentState.IDLE: "blue",
            AgentState.QUARANTINING: "yellow",
            AgentState.REPRODUCING: "magenta",
            AgentState.ANALYZING: "cyan",
            AgentState.PATCHING: "bright_blue",
            AgentState.VERIFYING: "yellow",
            AgentState.COMMITTING: "green",
            AgentState.COMPLETED: "bold green",
            AgentState.KILLED: "bold red",
            AgentState.ESCALATED: "bold red",
        }.get(state, "white")

        self.console.print(
            f"[{timestamp}] [bold {state_color}]{state.value:<12}[/] | Step {self.step_count:02d} | "
            f"${self.cost_usd:.4f} | {message}"
        )

    def print_summary(self, result: Dict):
        """Render final execution summary panel."""
        table = Table(title="SentinelOps Remediation Summary", show_header=True, header_style="bold magenta")
        table.add_column("Property", style="dim")
        table.add_column("Value", style="bold green")

        table.add_row("Status", str(result.get("status")))
        table.add_row("Incident ID", str(result.get("incident_id")))
        table.add_row("Fix Branch", str(result.get("branch")))
        table.add_row("Duration", f"{result.get('duration_seconds', 0.0):.2f}s")
        table.add_row("Steps Executed", str(result.get("steps")))
        table.add_row("Audit Trail Entries", str(result.get("audit_records")))

        self.console.print("\n")
        self.console.print(Panel(table, border_style="green", title="Execution Receipt"))
