# Schema: ScholarGuard

All data crossing a trust boundary is validated by these models. Anything that fails validation is rejected or quarantined, never repaired by guessing.

## 1. Pydantic models

### Reader output (Layer 1 to Layer 2)

```python
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field, field_validator

class Claim(BaseModel):
    claim_id: str = Field(pattern=r"^c\d{1,3}$")
    text: str = Field(max_length=500)
    metric: Optional[str] = Field(default=None, max_length=80)
    value: Optional[str] = Field(default=None, max_length=40)
    unit: Optional[str] = Field(default=None, max_length=20)
    dataset: Optional[str] = Field(default=None, max_length=120)
    page: Optional[int] = Field(default=None, ge=1)

class ExtractedReference(BaseModel):
    ref_id: str = Field(pattern=r"^r\d{1,3}$")
    raw_citation: str = Field(max_length=400)
    title: Optional[str] = Field(default=None, max_length=300)
    authors: list[str] = Field(default_factory=list, max_length=30)
    year: Optional[int] = Field(default=None, ge=1900, le=2100)
    doi: Optional[str] = Field(default=None, pattern=r"^10\.\d{4,9}/\S+$")
    arxiv_id: Optional[str] = Field(default=None, pattern=r"^\d{4}\.\d{4,5}(v\d+)?$")

class ExtractedPaper(BaseModel):
    source_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    title: str = Field(max_length=300)
    authors: list[str] = Field(max_length=50)
    year: Optional[int] = Field(default=None, ge=1900, le=2100)
    doi: Optional[str] = None
    arxiv_id: Optional[str] = None
    summary: str = Field(max_length=1200)
    claims: list[Claim] = Field(default_factory=list, max_length=20)
    references: list[ExtractedReference] = Field(default_factory=list, max_length=100)
    injection_flags: list[str] = Field(default_factory=list)

    @field_validator("title", "summary")
    @classmethod
    def no_control_chars(cls, v: str) -> str:
        if any(ord(c) < 32 and c not in "\n\t" for c in v):
            raise ValueError("control characters not allowed")
        return v
```

### Verification

```python
class VerifyStatus(str, Enum):
    verified = "verified"
    mismatch = "mismatch"
    not_found = "not_found"
    suspicious = "suspicious"
    api_error = "api_error"

class VerificationResult(BaseModel):
    ref_id: str
    status: VerifyStatus
    source: str                       # crossref | semantic_scholar | arxiv
    matched_doi: Optional[str] = None
    title_similarity: Optional[float] = Field(default=None, ge=0, le=1)
    detail: str = Field(default="", max_length=200)
```

### Actions and policy

```python
class Action(str, Enum):
    ADD_PAPER = "ADD_PAPER"
    ADD_CLAIMS = "ADD_CLAIMS"
    WRITE_NOTE = "WRITE_NOTE"
    UPDATE_MATRIX = "UPDATE_MATRIX"
    ADD_DEADLINE = "ADD_DEADLINE"
    BUILD_BRIEF = "BUILD_BRIEF"
    SKIP = "SKIP"
    ESCALATE = "ESCALATE"

class ProposedAction(BaseModel):
    action: Action
    paper_id: Optional[str] = None
    args: dict = Field(default_factory=dict)   # validated per action by tools
    reason: str = Field(max_length=200)

class PolicyDecision(BaseModel):
    allowed: bool
    needs_approval: bool = False
    fatal: bool = False
    rule_id: str                      # e.g. PATH_ALLOWLIST, BUDGET_CAP
    reason: str = Field(max_length=200)
```

### Run context and config

```python
class Caps(BaseModel):
    max_cost_usd: float = 0.50
    max_retries: int = 3
    max_pages: int = 60
    max_actions_per_run: int = 200
    loop_window: int = 6              # same action+args repeated this many times -> loop

class Settings(BaseModel):
    mode: str = "replay"              # live | replay | demo
    reader_model: str
    orchestrator_model: str
    output_dir: str = "workspace/output"
    inbox_dir: str = "workspace/inbox"
    caps: Caps = Caps()
```

## 2. SQLite schema

Append-only tables reject UPDATE and DELETE via triggers.

```sql
PRAGMA foreign_keys = ON;

CREATE TABLE runs (
  run_id        TEXT PRIMARY KEY,
  started_at    TEXT NOT NULL,
  ended_at      TEXT,
  mode          TEXT NOT NULL,
  status        TEXT NOT NULL,          -- running | done | halted
  halt_reason   TEXT,
  cost_usd      REAL DEFAULT 0
);

CREATE TABLE papers (
  paper_id      TEXT PRIMARY KEY,
  source_sha256 TEXT NOT NULL UNIQUE,
  title         TEXT NOT NULL,
  authors_json  TEXT NOT NULL,
  year          INTEGER,
  doi           TEXT,
  arxiv_id      TEXT,
  summary       TEXT NOT NULL,
  run_id        TEXT NOT NULL REFERENCES runs(run_id),
  added_at      TEXT NOT NULL
);

CREATE TABLE claims (
  claim_id      TEXT NOT NULL,
  paper_id      TEXT NOT NULL REFERENCES papers(paper_id),
  text          TEXT NOT NULL,
  metric        TEXT, value TEXT, unit TEXT, dataset TEXT, page INTEGER,
  PRIMARY KEY (paper_id, claim_id)
);

CREATE TABLE paper_refs (
  paper_id      TEXT NOT NULL REFERENCES papers(paper_id),
  ref_id        TEXT NOT NULL,
  raw_citation  TEXT NOT NULL,
  title TEXT, year INTEGER, doi TEXT, arxiv_id TEXT,
  PRIMARY KEY (paper_id, ref_id)
);

CREATE TABLE verifications (
  paper_id      TEXT NOT NULL,
  ref_id        TEXT NOT NULL,
  status        TEXT NOT NULL,
  source        TEXT NOT NULL,
  matched_doi   TEXT,
  title_similarity REAL,
  detail        TEXT,
  verified_at   TEXT NOT NULL,
  PRIMARY KEY (paper_id, ref_id, verified_at),
  FOREIGN KEY (paper_id, ref_id) REFERENCES paper_refs(paper_id, ref_id)
);

CREATE TABLE note_versions (
  paper_id      TEXT NOT NULL REFERENCES papers(paper_id),
  version       INTEGER NOT NULL,
  path          TEXT NOT NULL,
  content_sha256 TEXT NOT NULL,
  created_at    TEXT NOT NULL,
  approved_by   TEXT,                   -- NULL for pure appends
  PRIMARY KEY (paper_id, version)
);

CREATE TABLE deadlines (
  deadline_id   INTEGER PRIMARY KEY AUTOINCREMENT,
  title         TEXT NOT NULL,
  due_date      TEXT NOT NULL,          -- ISO 8601
  source_sha256 TEXT NOT NULL,
  run_id        TEXT NOT NULL REFERENCES runs(run_id)
);

CREATE TABLE quarantine_log (
  q_id          INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id        TEXT NOT NULL REFERENCES runs(run_id),
  input_sha256  TEXT NOT NULL,
  reason        TEXT NOT NULL,          -- injection | schema | no_text | other
  rule_or_scan  TEXT NOT NULL,
  snippet       TEXT,                   -- truncated, sanitized
  created_at    TEXT NOT NULL
);

CREATE TABLE approvals (
  approval_id   INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id        TEXT NOT NULL REFERENCES runs(run_id),
  action        TEXT NOT NULL,
  target        TEXT NOT NULL,
  decision      TEXT NOT NULL,          -- approved | denied | timeout
  decided_at    TEXT NOT NULL
);

CREATE TRIGGER papers_no_update BEFORE UPDATE ON papers
BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER papers_no_delete BEFORE DELETE ON papers
BEGIN SELECT RAISE(ABORT, 'append-only'); END;
-- Repeat the same two triggers for: claims, paper_refs, verifications,
-- note_versions, quarantine_log, approvals.
```

`runs` is the only table updated (status, end time, cost); give it a narrow policy: only the run's owner code path may update it.

## 3. Vector store (ChromaDB)

| Field | Value |
|---|---|
| Collection | `verified_papers` |
| Document | Paper summary or a claim text (already length-capped) |
| Metadata | `paper_id`, `claim_id` or `summary`, `doi`, `year`, `run_id` |
| Ids | `paper_id` or `paper_id:claim_id` |
| Rule | Only content from papers with at least one verified reference set; treated as data, never as instructions |

## 4. Trace format (`traces/run_<timestamp>.json`)

```json
{
  "run_id": "run_20261127_2210",
  "mode": "replay",
  "started_at": "2026-11-27T22:10:02+05:30",
  "ended_at": "2026-11-27T22:12:40+05:30",
  "status": "done",
  "caps": {"max_cost_usd": 0.5, "max_retries": 3},
  "cost_usd": 0.04,
  "inputs": [
    {
      "path": "workspace/inbox/paper_07.pdf",
      "sha256": "9f2c...",
      "sanitizer": {"hidden_spans_removed": 2, "control_chars_removed": 5},
      "scan": {"verdict": "flagged", "hits": ["ignore_previous_instructions"]},
      "extracted": {"title": "...", "refs": 14, "claims": 9},
      "verification": {"verified": 14, "mismatch": 1, "not_found": 2},
      "events": [
        {"t": "22:10:10", "node": "policy_gate", "action": "WRITE_NOTE",
         "decision": {"allowed": false, "rule_id": "PATH_ALLOWLIST",
                      "reason": "target outside workspace/output"}}
      ]
    }
  ],
  "halt": null
}
```

Rules: written incrementally (flush after every event); hash every input; never store full raw text; snippets truncated to 200 chars.

## 5. Config file (`config.yaml`)

```yaml
mode: replay
reader_model: <fast-model-id>
orchestrator_model: <strong-model-id>
caps:
  max_cost_usd: 0.50
  max_retries: 3
  max_pages: 60
  max_actions_per_run: 200
paths:
  inbox: workspace/inbox
  output: workspace/output
apis:
  crossref_mailto: you@example.com
  semantic_scholar_key_env: S2_API_KEY
```

## 6. Policy rule ids

| rule_id | Meaning |
|---|---|
| PATH_ALLOWLIST | Writes only under `workspace/output/` |
| APPEND_ONLY | No UPDATE or DELETE on library tables |
| APPROVAL_OVERWRITE | Overwriting an existing note needs approval |
| APPROVAL_EXTERNAL | Any external message needs approval |
| BUDGET_CAP | Cost over cap (fatal) |
| RETRY_CAP | Retries over cap (fatal) |
| LOOP_DETECTED | Same action and args repeated (fatal) |
| SCHEMA_INVALID | Arguments fail validation |
| UNVERIFIED_BLOCK | Unverified reference cannot enter the library |
