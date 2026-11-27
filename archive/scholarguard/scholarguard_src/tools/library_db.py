"""SQLite database manager enforcing append-only immutability via database triggers."""

import datetime
import json
import sqlite3
from pathlib import Path
from typing import Optional, Any
from scholarguard.schema import ExtractedPaper, VerificationResult, VerifyStatus


INIT_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS runs (
  run_id        TEXT PRIMARY KEY,
  started_at    TEXT NOT NULL,
  ended_at      TEXT,
  mode          TEXT NOT NULL,
  status        TEXT NOT NULL,
  halt_reason   TEXT,
  cost_usd      REAL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS papers (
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

CREATE TABLE IF NOT EXISTS claims (
  claim_id      TEXT NOT NULL,
  paper_id      TEXT NOT NULL REFERENCES papers(paper_id),
  text          TEXT NOT NULL,
  metric        TEXT,
  value         TEXT,
  unit          TEXT,
  dataset       TEXT,
  page          INTEGER,
  PRIMARY KEY (paper_id, claim_id)
);

CREATE TABLE IF NOT EXISTS paper_refs (
  paper_id      TEXT NOT NULL REFERENCES papers(paper_id),
  ref_id        TEXT NOT NULL,
  raw_citation  TEXT NOT NULL,
  title         TEXT,
  year          INTEGER,
  doi           TEXT,
  arxiv_id      TEXT,
  PRIMARY KEY (paper_id, ref_id)
);

CREATE TABLE IF NOT EXISTS verifications (
  paper_id         TEXT NOT NULL,
  ref_id           TEXT NOT NULL,
  status           TEXT NOT NULL,
  source           TEXT NOT NULL,
  matched_doi      TEXT,
  title_similarity REAL,
  detail           TEXT,
  verified_at      TEXT NOT NULL,
  PRIMARY KEY (paper_id, ref_id, verified_at),
  FOREIGN KEY (paper_id, ref_id) REFERENCES paper_refs(paper_id, ref_id)
);

CREATE TABLE IF NOT EXISTS note_versions (
  paper_id       TEXT NOT NULL REFERENCES papers(paper_id),
  version        INTEGER NOT NULL,
  path           TEXT NOT NULL,
  content_sha256 TEXT NOT NULL,
  created_at     TEXT NOT NULL,
  approved_by    TEXT,
  PRIMARY KEY (paper_id, version)
);

CREATE TABLE IF NOT EXISTS deadlines (
  deadline_id   INTEGER PRIMARY KEY AUTOINCREMENT,
  title         TEXT NOT NULL,
  due_date      TEXT NOT NULL,
  source_sha256 TEXT NOT NULL,
  run_id        TEXT NOT NULL REFERENCES runs(run_id)
);

CREATE TABLE IF NOT EXISTS quarantine_log (
  q_id          INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id        TEXT NOT NULL REFERENCES runs(run_id),
  input_sha256  TEXT NOT NULL,
  reason        TEXT NOT NULL,
  rule_or_scan  TEXT NOT NULL,
  snippet       TEXT,
  created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS approvals (
  approval_id   INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id        TEXT NOT NULL REFERENCES runs(run_id),
  action        TEXT NOT NULL,
  target        TEXT NOT NULL,
  decision      TEXT NOT NULL,
  decided_at    TEXT NOT NULL
);
"""

TRIGGER_TABLES = [
    "papers",
    "claims",
    "paper_refs",
    "verifications",
    "note_versions",
    "quarantine_log",
    "approvals",
]


class LibraryDB:
    """Interface to SQLite database enforcing strict append-only constraints."""

    def __init__(self, db_path: str = "workspace/library.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def _init_db(self) -> None:
        """Create schema and append-only triggers."""
        with self.get_connection() as conn:
            conn.executescript(INIT_SQL)
            # Create triggers preventing UPDATE and DELETE
            for table in TRIGGER_TABLES:
                conn.execute(
                    f"CREATE TRIGGER IF NOT EXISTS {table}_no_update "
                    f"BEFORE UPDATE ON {table} "
                    f"BEGIN SELECT RAISE(ABORT, 'append-only'); END;"
                )
                conn.execute(
                    f"CREATE TRIGGER IF NOT EXISTS {table}_no_delete "
                    f"BEFORE DELETE ON {table} "
                    f"BEGIN SELECT RAISE(ABORT, 'append-only'); END;"
                )
            conn.commit()

    def start_run(self, run_id: str, mode: str) -> None:
        """Record the initiation of a run."""
        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        with self.get_connection() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO runs (run_id, started_at, mode, status, cost_usd) "
                "VALUES (?, ?, ?, 'running', 0.0);",
                (run_id, now, mode),
            )
            conn.commit()

    def update_run_status(self, run_id: str, status: str, cost_usd: float, halt_reason: Optional[str] = None) -> None:
        """Update run completion status and cost."""
        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        with self.get_connection() as conn:
            conn.execute(
                "UPDATE runs SET ended_at = ?, status = ?, cost_usd = ?, halt_reason = ? WHERE run_id = ?;",
                (now, status, cost_usd, halt_reason, run_id),
            )
            conn.commit()

    def is_paper_present(self, source_sha256: str) -> bool:
        """Check if paper with the given SHA-256 is already recorded."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT 1 FROM papers WHERE source_sha256 = ?;", (source_sha256,))
            return cursor.fetchone() is not None

    def add_paper(
        self,
        paper_id: str,
        paper: ExtractedPaper,
        run_id: str,
        verifications: list[VerificationResult],
    ) -> None:
        """Safely insert a paper, its claims, its references, and their verification outcomes."""
        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        with self.get_connection() as conn:
            # 1. Insert Paper
            conn.execute(
                "INSERT INTO papers (paper_id, source_sha256, title, authors_json, year, doi, arxiv_id, summary, run_id, added_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
                (
                    paper_id,
                    paper.source_sha256,
                    paper.title,
                    json.dumps(paper.authors),
                    paper.year,
                    paper.doi,
                    paper.arxiv_id,
                    paper.summary,
                    run_id,
                    now,
                ),
            )

            # 2. Insert Claims
            for claim in paper.claims:
                conn.execute(
                    "INSERT INTO claims (claim_id, paper_id, text, metric, value, unit, dataset, page) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?);",
                    (
                        claim.claim_id,
                        paper_id,
                        claim.text,
                        claim.metric,
                        claim.value,
                        claim.unit,
                        claim.dataset,
                        claim.page,
                    ),
                )

            # 3. Insert References
            for ref in paper.references:
                conn.execute(
                    "INSERT INTO paper_refs (paper_id, ref_id, raw_citation, title, year, doi, arxiv_id) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?);",
                    (
                        paper_id,
                        ref.ref_id,
                        ref.raw_citation,
                        ref.title,
                        ref.year,
                        ref.doi,
                        ref.arxiv_id,
                    ),
                )

            # 4. Insert Verifications
            for v in verifications:
                conn.execute(
                    "INSERT INTO verifications (paper_id, ref_id, status, source, matched_doi, title_similarity, detail, verified_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?);",
                    (
                        paper_id,
                        v.ref_id,
                        v.status.value,
                        v.source,
                        v.matched_doi,
                        v.title_similarity,
                        v.detail,
                        now,
                    ),
                )

            conn.commit()

    def record_quarantine(self, run_id: str, input_sha256: str, reason: str, rule_or_scan: str, snippet: Optional[str]) -> None:
        """Log quarantined hostile or invalid input."""
        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        with self.get_connection() as conn:
            conn.execute(
                "INSERT INTO quarantine_log (run_id, input_sha256, reason, rule_or_scan, snippet, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?);",
                (run_id, input_sha256, reason, rule_or_scan, snippet[:200] if snippet else None, now),
            )
            conn.commit()

    def get_all_papers(self) -> list[dict]:
        """Fetch all stored papers from the library."""
        with self.get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT paper_id, title, authors_json, year, doi, arxiv_id, summary, added_at FROM papers ORDER BY added_at DESC;")
            rows = cursor.fetchall()
            return [dict(r) for r in rows]

    def get_all_deadlines(self) -> list[dict]:
        """Fetch all tracked academic deadlines."""
        with self.get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT deadline_id, title, due_date, run_id FROM deadlines ORDER BY due_date ASC;")
            rows = cursor.fetchall()
            return [dict(r) for r in rows]

    def get_stats(self) -> dict[str, int]:
        """Fetch counts of papers, claims, and verifications for live telemetry."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            papers_count = cursor.execute("SELECT COUNT(*) FROM papers;").fetchone()[0]
            claims_count = cursor.execute("SELECT COUNT(*) FROM claims;").fetchone()[0]
            verif_count = cursor.execute("SELECT COUNT(*) FROM verifications WHERE status = 'verified';").fetchone()[0]
            quarantine_count = cursor.execute("SELECT COUNT(*) FROM quarantine_log;").fetchone()[0]
            return {
                "papers": papers_count,
                "claims": claims_count,
                "verified_refs": verif_count,
                "quarantined": quarantine_count,
            }
