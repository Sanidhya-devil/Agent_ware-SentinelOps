"""Configuration and operational limits for ScholarGuard."""

import os
from pathlib import Path
from typing import Optional
import yaml
from pydantic import BaseModel, Field


class Caps(BaseModel):
    """Hard execution constraints enforced across runs."""
    max_cost_usd: float = 0.50
    max_retries: int = 3
    max_pages: int = 60
    max_actions_per_run: int = 200
    loop_window: int = 6              # Repeated action+args within window triggers loop halt


class PathsConfig(BaseModel):
    """File system directory configuration."""
    inbox: str = "workspace/inbox"
    output: str = "workspace/output"
    quarantine: str = "workspace/quarantine"
    traces: str = "traces"
    db: str = "workspace/library.db"


class ApisConfig(BaseModel):
    """External API settings."""
    crossref_mailto: str = "scholarguard@example.com"
    semantic_scholar_key_env: str = "S2_API_KEY"


class Settings(BaseModel):
    """Global system configuration."""
    mode: str = "replay"              # live | replay | demo
    reader_model: str = "gemini-2.5-flash"
    orchestrator_model: str = "gemini-2.5-pro"
    caps: Caps = Field(default_factory=Caps)
    paths: PathsConfig = Field(default_factory=PathsConfig)
    apis: ApisConfig = Field(default_factory=ApisConfig)


def load_config(config_path: str = "config.yaml") -> Settings:
    """Load settings from a YAML file, falling back to safe defaults if missing."""
    p = Path(config_path)
    if not p.is_file():
        return Settings()

    with open(p, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}

    caps_data = data.get("caps", {})
    paths_data = data.get("paths", {})
    apis_data = data.get("apis", {})

    return Settings(
        mode=data.get("mode", "replay"),
        reader_model=data.get("reader_model", "gemini-2.5-flash"),
        orchestrator_model=data.get("orchestrator_model", "gemini-2.5-pro"),
        caps=Caps(**caps_data),
        paths=PathsConfig(**paths_data),
        apis=ApisConfig(**apis_data),
    )
