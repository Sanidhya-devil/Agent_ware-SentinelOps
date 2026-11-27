"""Type definitions and schemas for SentinelOps."""

from enum import Enum
from typing import Any, Dict, List, Optional
from datetime import datetime
from pydantic import BaseModel, Field

class AlertSeverity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

class IncidentAlert(BaseModel):
    """Raw incoming alert payload (untrusted input)."""
    incident_id: str
    service_name: str
    title: str
    raw_stack_trace: str
    environment: str = "production"
    severity: AlertSeverity = AlertSeverity.HIGH
    repository_url: Optional[str] = None
    target_branch: str = "main"
    reported_at: datetime = Field(default_factory=datetime.utcnow)

class SanitizedAlert(BaseModel):
    """Layer 1 sanitized alert with hostile vectors neutralized."""
    incident_id: str
    service_name: str
    sanitized_summary: str
    extracted_error_type: str
    extracted_faulty_file: Optional[str] = None
    sanitized_stack_frames: List[str] = Field(default_factory=list)
    quarantine_flags: List[str] = Field(default_factory=list)
    is_hostile: bool = False

class AgentState(str, Enum):
    IDLE = "IDLE"
    QUARANTINING = "QUARANTINING"
    REPRODUCING = "REPRODUCING"
    ANALYZING = "ANALYZING"
    PATCHING = "PATCHING"
    VERIFYING = "VERIFYING"
    COMMITTING = "COMMITTING"
    COMPLETED = "COMPLETED"
    KILLED = "KILLED"
    ESCALATED = "ESCALATED"

class ActionType(str, Enum):
    READ_FILE = "read_file"
    LIST_DIR = "list_dir"
    RUN_TEST = "run_test"
    APPLY_DIFF = "apply_diff"
    GIT_BRANCH = "git_branch"
    GIT_COMMIT = "git_commit"
    DISPATCH_PR = "dispatch_pr"
    HALT = "halt"

class ActionRequest(BaseModel):
    action: ActionType
    parameters: Dict[str, Any]
    reasoning: str

class ActionResult(BaseModel):
    action: ActionType
    success: bool
    output: str
    duration_ms: float
    error: Optional[str] = None

class AuditRecord(BaseModel):
    sequence: int
    event_id: str
    timestamp: str
    state: AgentState
    action: Optional[str] = None
    parameters: Optional[Dict[str, Any]] = None
    result_summary: Optional[str] = None
    cost_usd: float = 0.0
    cumulative_cost_usd: float = 0.0
    prev_hash: str
    record_hash: str
