"""Deadlines extraction and tracking tool."""

import datetime
from typing import Optional
from scholarguard.tools.library_db import LibraryDB


class DeadlinesTool:
    """Manages tracking submission deadlines extracted from CFPs and reading lists."""

    def __init__(self, db: LibraryDB):
        self.db = db

    def add_deadline(self, title: str, due_date_iso: str, source_sha256: str, run_id: str) -> int:
        """Insert a tracked deadline into the deadlines table."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO deadlines (title, due_date, source_sha256, run_id) "
                "VALUES (?, ?, ?, ?);",
                (title, due_date_iso, source_sha256, run_id),
            )
            conn.commit()
            return cursor.lastrowid
