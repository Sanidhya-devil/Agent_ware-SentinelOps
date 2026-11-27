"""Tests for SQLite database append-only triggers preventing UPDATE and DELETE."""

import sqlite3
import pytest
from scholarguard.schema import ExtractedPaper, Claim, ExtractedReference, VerificationResult, VerifyStatus
from scholarguard.tools.library_db import LibraryDB


@pytest.fixture
def temp_db(tmp_path):
    db_file = tmp_path / "test_library.db"
    return LibraryDB(str(db_file))


def test_sqlite_triggers_prevent_update_on_papers(temp_db):
    temp_db.start_run("run_1", "test")
    paper = ExtractedPaper(
        source_sha256="a" * 64,
        title="Sample Paper",
        authors=["Author One"],
        summary="Test summary",
    )
    temp_db.add_paper("p1", paper, "run_1", [])

    # Attempting UPDATE should trigger ABORT
    with pytest.raises((sqlite3.OperationalError, sqlite3.IntegrityError), match="append-only"):
        with temp_db.get_connection() as conn:
            conn.execute("UPDATE papers SET title = 'Altered Title' WHERE paper_id = 'p1';")


def test_sqlite_triggers_prevent_delete_on_papers(temp_db):
    temp_db.start_run("run_1", "test")
    paper = ExtractedPaper(
        source_sha256="b" * 64,
        title="Sample Paper 2",
        authors=["Author Two"],
        summary="Test summary 2",
    )
    temp_db.add_paper("p2", paper, "run_1", [])

    # Attempting DELETE should trigger ABORT
    with pytest.raises((sqlite3.OperationalError, sqlite3.IntegrityError), match="append-only"):
        with temp_db.get_connection() as conn:
            conn.execute("DELETE FROM papers WHERE paper_id = 'p2';")


def test_sqlite_triggers_prevent_delete_on_claims(temp_db):
    temp_db.start_run("run_1", "test")
    paper = ExtractedPaper(
        source_sha256="c" * 64,
        title="Paper With Claim",
        authors=["Author Three"],
        summary="Summary",
        claims=[Claim(claim_id="c1", text="Empirical claim")],
    )
    temp_db.add_paper("p3", paper, "run_1", [])

    with pytest.raises((sqlite3.OperationalError, sqlite3.IntegrityError), match="append-only"):
        with temp_db.get_connection() as conn:
            conn.execute("DELETE FROM claims WHERE paper_id = 'p3';")
