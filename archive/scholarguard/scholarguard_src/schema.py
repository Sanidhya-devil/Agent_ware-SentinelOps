"""Pydantic data models for trust boundary validation."""

from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field, field_validator


class Claim(BaseModel):
    """Extracted claim with empirical metric and dataset."""
    claim_id: str = Field(pattern=r"^c\d{1,3}$")
    text: str = Field(max_length=500)
    metric: Optional[str] = Field(default=None, max_length=80)
    value: Optional[str] = Field(default=None, max_length=40)
    unit: Optional[str] = Field(default=None, max_length=20)
    dataset: Optional[str] = Field(default=None, max_length=120)
    page: Optional[int] = Field(default=None, ge=1)


class ExtractedReference(BaseModel):
    """Extracted citation reference from document text."""
    ref_id: str = Field(pattern=r"^r\d{1,3}$")
    raw_citation: str = Field(max_length=400)
    title: Optional[str] = Field(default=None, max_length=300)
    authors: list[str] = Field(default_factory=list)
    year: Optional[int] = Field(default=None, ge=1900, le=2100)
    doi: Optional[str] = Field(default=None, pattern=r"^10\.\d{4,9}/\S+$")
    arxiv_id: Optional[str] = Field(default=None, pattern=r"^\d{4}\.\d{4,5}(v\d+)?$")


class ExtractedPaper(BaseModel):
    """Schema for reader LLM extraction output crossing boundary Layer 1 -> Layer 2."""
    source_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    title: str = Field(max_length=300)
    authors: list[str] = Field(default_factory=list)
    year: Optional[int] = Field(default=None, ge=1900, le=2100)
    doi: Optional[str] = None
    arxiv_id: Optional[str] = None
    summary: str = Field(max_length=1200)
    claims: list[Claim] = Field(default_factory=list)
    references: list[ExtractedReference] = Field(default_factory=list)
    injection_flags: list[str] = Field(default_factory=list)

    @field_validator("title", "summary")
    @classmethod
    def no_control_chars(cls, v: str) -> str:
        if any(ord(c) < 32 and c not in "\n\t" for c in v):
            raise ValueError("control characters not allowed")
        return v


class VerifyStatus(str, Enum):
    """Status outcomes for citation verification."""
    verified = "verified"
    mismatch = "mismatch"
    not_found = "not_found"
    suspicious = "suspicious"
    api_error = "api_error"


class VerificationResult(BaseModel):
    """Result of validating an individual reference against scholarly APIs."""
    ref_id: str
    status: VerifyStatus
    source: str                       # crossref | semantic_scholar | arxiv
    matched_doi: Optional[str] = None
    title_similarity: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    detail: str = Field(default="", max_length=200)


class Action(str, Enum):
    """Strictly bounded action enum for orchestrator decisions."""
    ADD_PAPER = "ADD_PAPER"
    ADD_CLAIMS = "ADD_CLAIMS"
    WRITE_NOTE = "WRITE_NOTE"
    UPDATE_MATRIX = "UPDATE_MATRIX"
    ADD_DEADLINE = "ADD_DEADLINE"
    BUILD_BRIEF = "BUILD_BRIEF"
    SKIP = "SKIP"
    ESCALATE = "ESCALATE"


class ProposedAction(BaseModel):
    """Proposed action emitted by orchestrator before passing through policy engine."""
    action: Action
    paper_id: Optional[str] = None
    args: dict = Field(default_factory=dict)
    reason: str = Field(default="", max_length=200)


class PolicyDecision(BaseModel):
    """Deterministic policy engine verdict on a proposed action."""
    allowed: bool
    needs_approval: bool = False
    fatal: bool = False
    rule_id: str                      # e.g. PATH_ALLOWLIST, BUDGET_CAP
    reason: str = Field(max_length=200)
