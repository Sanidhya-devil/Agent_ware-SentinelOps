"""Versioned markdown note generation with YAML frontmatter and defense-in-depth path validation."""

import datetime
from pathlib import Path
from typing import Optional
from scholarguard.audit.hashing import hash_text
from scholarguard.schema import ExtractedPaper, VerificationResult, VerifyStatus
from scholarguard.tools.library_db import LibraryDB


class NotesTool:
    """Creates and versions structured research notes under workspace/output/notes/."""

    def __init__(self, output_dir: str = "workspace/output", db: Optional[LibraryDB] = None):
        self.output_dir = Path(output_dir).resolve()
        self.notes_dir = self.output_dir / "notes"
        self.notes_dir.mkdir(parents=True, exist_ok=True)
        self.db = db

    def write_note(
        self,
        paper_id: str,
        paper: ExtractedPaper,
        verifications: list[VerificationResult],
        run_id: str,
    ) -> Path:
        """Generate or version a paper note file."""
        # Defense in depth path check
        target_file = (self.notes_dir / f"{paper_id}.md").resolve()
        target_file.relative_to(self.output_dir)  # Raises ValueError if outside

        # Calculate version
        version = 1
        if target_file.exists():
            # In append-only mode, we write a versioned file or update version counter
            version_file = self.notes_dir / f"{paper_id}_v2.md"
            idx = 2
            while version_file.exists():
                idx += 1
                version_file = self.notes_dir / f"{paper_id}_v{idx}.md"
            target_file = version_file
            version = idx

        # Build Markdown content
        authors_str = ", ".join(paper.authors)
        claims_md = "\n".join(
            f"- **[{c.claim_id}]** {c.text}" + (f" *(Metric: {c.metric}={c.value} on {c.dataset or 'N/A'})*" if c.metric else "")
            for c in paper.claims
        ) or "_No quantifiable claims extracted._"

        verif_map = {v.ref_id: v for v in verifications}
        refs_md = "\n".join(
            f"- **[{r.ref_id}]** {r.raw_citation} — `[{verif_map.get(r.ref_id, VerificationResult(ref_id=r.ref_id, status=VerifyStatus.not_found, source='none')).status.value}]`"
            for r in paper.references
        ) or "_No references extracted._"

        content = f"""---
paper_id: "{paper_id}"
title: "{paper.title.replace('"', '')}"
authors: "{authors_str}"
year: {paper.year or 'null'}
doi: "{paper.doi or ''}"
arxiv_id: "{paper.arxiv_id or ''}"
source_sha256: "{paper.source_sha256}"
run_id: "{run_id}"
version: {version}
created_at: "{datetime.datetime.now(datetime.timezone.utc).isoformat()}"
---

# {paper.title}

## Authors
{authors_str} ({paper.year or 'N/A'})

## Summary
{paper.summary}

## Extracted Empirical Claims
{claims_md}

## Citation Verification Audit
{refs_md}
"""
        with open(target_file, "w", encoding="utf-8") as f:
            f.write(content)

        # Record in note_versions table
        if self.db:
            content_sha = hash_text(content)
            now = datetime.datetime.now(datetime.timezone.utc).isoformat()
            with self.db.get_connection() as conn:
                conn.execute(
                    "INSERT INTO note_versions (paper_id, version, path, content_sha256, created_at, approved_by) "
                    "VALUES (?, ?, ?, ?, ?, NULL);",
                    (paper_id, version, str(target_file), content_sha, now),
                )
                conn.commit()

        return target_file
