"""Global configuration for SentinelOps."""

from pathlib import Path
import os
from pydantic import BaseModel, Field

class Settings(BaseModel):
    # Operating Mode
    mock_mode: bool = Field(default_factory=lambda: os.getenv("MOCK_MODE", "true").lower() == "true")
    
    # Gemini Configuration
    gemini_api_key: str = Field(default_factory=lambda: os.getenv("GEMINI_API_KEY", ""))
    gemini_flash_model: str = Field(default_factory=lambda: os.getenv("GEMINI_FLASH_MODEL", "gemini-1.5-flash"))
    gemini_pro_model: str = Field(default_factory=lambda: os.getenv("GEMINI_PRO_MODEL", "gemini-1.5-pro"))
    
    # Budgets & Limits
    max_steps: int = Field(default_factory=lambda: int(os.getenv("MAX_STEPS", "10")))
    budget_limit_usd: float = Field(default_factory=lambda: float(os.getenv("BUDGET_LIMIT_USD", "0.50")))
    execution_timeout_seconds: int = Field(default_factory=lambda: int(os.getenv("EXECUTION_TIMEOUT_SECONDS", "45")))
    
    # Paths
    base_dir: Path = Field(default_factory=lambda: Path(__file__).resolve().parent.parent.parent)
    sandbox_dir: Path = Field(default_factory=lambda: Path(__file__).resolve().parent.parent.parent / "workspace" / "sandbox")
    traces_dir: Path = Field(default_factory=lambda: Path(__file__).resolve().parent.parent.parent / "traces")
    audit_log_path: Path = Field(default_factory=lambda: Path(__file__).resolve().parent.parent.parent / "traces" / "audit_ledger.jsonl")

settings = Settings()
