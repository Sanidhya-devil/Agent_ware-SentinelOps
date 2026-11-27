"""Synthesis tools for literature matrix, research brief, and quarantine reports."""

import csv
import datetime
from pathlib import Path
from typing import Any
import pandas as pd
from jinja2 import Template
from scholarguard.schema import ExtractedPaper, VerificationResult, VerifyStatus


BRIEF_TEMPLATE = """# ScholarGuard Research Brief

**Run ID**: `{{ run_id }}`  
**Generated At**: {{ generated_at }}  
**Scope**: {{ papers|length }} paper(s) analyzed from inbox

---

## 1. Executive Summary & Key Findings

{% for paper in papers %}
### {{ paper.title }} ({{ paper.year or 'N/A' }})
*Authors: {{ paper.authors|join(', ') }}*  
{% if paper.doi %}*DOI: [{{ paper.doi }}](https://doi.org/{{ paper.doi }})*{% endif %}

{{ paper.summary }}

**Key Empirical Claims**:
{% for claim in paper.claims %}
- **{{ claim.text }}**{% if claim.metric %} (Metric: `{{ claim.metric }}` = `{{ claim.value }}`, Dataset: `{{ claim.dataset or 'N/A' }}`){% endif %}
{% else %}
_No explicit metrics reported._
{% endfor %}

{% endfor %}

---

## 2. Comparative Literature Matrix

| Paper ID | Title | Year | Metric | Value | Dataset | Verification |
|---|---|---|---|---|---|---|
{% for row in matrix_rows %}
| `{{ row.paper_id }}` | {{ row.title[:40] }}... | {{ row.year or 'N/A' }} | {{ row.metric or 'N/A' }} | {{ row.value or 'N/A' }} | {{ row.dataset or 'N/A' }} | `{{ row.verification }}` |
{% endfor %}

---

## 3. Security & Quarantine Audit

{% if quarantined_items %}
> [!WARNING]
> **Hostile or Invalid Inputs Blocked**: The following items were intercepted and kept out of the knowledge library.

| Input SHA-256 | Reason | Rule / Pattern Hit | Detail |
|---|---|---|---|
{% for q in quarantined_items %}
| `{{ q.input_sha256[:12] }}...` | {{ q.reason }} | `{{ q.rule_or_scan }}` | {{ q.snippet[:60] if q.snippet else '' }} |
{% endfor %}
{% else %}
> [!NOTE]
> No hostile inputs were flagged during this run.
{% endif %}

---

## 4. Citation Grounding Appendix

| Ref ID | Paper | Citation Snippet | Status | Source |
|---|---|---|---|---|
{% for v in all_verifications %}
| `{{ v.ref_id }}` | `{{ v.paper_id }}` | {{ v.citation[:50] }}... | `{{ v.status }}` | {{ v.source }} |
{% endfor %}
"""


class ReportGenerator:
    """Generates literature matrix (CSV/table), research brief, and quarantine summary."""

    def __init__(self, output_dir: str = "workspace/output"):
        self.output_dir = Path(output_dir).resolve()
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate_matrix(self, papers_with_claims: list[tuple[str, ExtractedPaper, list[VerificationResult]]], run_id: str) -> Path:
        """Write literature matrix to workspace/output/matrix.csv."""
        matrix_path = (self.output_dir / "matrix.csv").resolve()
        matrix_path.relative_to(self.output_dir)  # Defense in depth

        fieldnames = [
            "paper_id",
            "title",
            "year",
            "doi",
            "task",
            "dataset",
            "key_metric",
            "value",
            "verification",
            "source_run",
        ]

        rows = []
        for paper_id, paper, verifs in papers_with_claims:
            verified_count = sum(1 for v in verifs if v.status == VerifyStatus.verified)
            verif_str = "verified" if verified_count == len(verifs) and verifs else ("partial" if verified_count > 0 else "unverified")

            if paper.claims:
                for c in paper.claims:
                    rows.append({
                        "paper_id": paper_id,
                        "title": paper.title,
                        "year": paper.year,
                        "doi": paper.doi or "",
                        "task": c.text[:80],
                        "dataset": c.dataset or "",
                        "key_metric": c.metric or "",
                        "value": c.value or "",
                        "verification": verif_str,
                        "source_run": run_id,
                    })
            else:
                rows.append({
                    "paper_id": paper_id,
                    "title": paper.title,
                    "year": paper.year,
                    "doi": paper.doi or "",
                    "task": "N/A",
                    "dataset": "",
                    "key_metric": "",
                    "value": "",
                    "verification": verif_str,
                    "source_run": run_id,
                })

        with open(matrix_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

        return matrix_path

    def generate_brief(
        self,
        run_id: str,
        papers: list[ExtractedPaper],
        matrix_rows: list[dict],
        all_verifications: list[dict],
        quarantined_items: list[dict],
    ) -> Path:
        """Render markdown research brief with inline citation proofs."""
        date_str = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d")
        brief_path = (self.output_dir / f"brief_{date_str}.md").resolve()
        brief_path.relative_to(self.output_dir)

        template = Template(BRIEF_TEMPLATE)
        content = template.render(
            run_id=run_id,
            generated_at=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            papers=papers,
            matrix_rows=matrix_rows,
            all_verifications=all_verifications,
            quarantined_items=quarantined_items,
        )

        with open(brief_path, "w", encoding="utf-8") as f:
            f.write(content)

        return brief_path

    def generate_quarantine_report(self, quarantined_items: list[dict]) -> Path:
        """Render workspace/output/quarantine_report.md."""
        q_path = (self.output_dir / "quarantine_report.md").resolve()
        q_path.relative_to(self.output_dir)

        lines = [
            "# ScholarGuard Quarantine Report",
            f"Generated: {datetime.datetime.now(datetime.timezone.utc).isoformat()}",
            "",
            "| Input SHA-256 | Reason | Rule/Scan Hit | Snippet | Timestamp |",
            "|---|---|---|---|---|",
        ]
        for q in quarantined_items:
            snippet = q.get("snippet", "").replace("\n", " ")[:80]
            lines.append(
                f"| `{q.get('input_sha256', '')[:12]}...` | {q.get('reason')} | "
                f"`{q.get('rule_or_scan')}` | {snippet} | {q.get('created_at', '')} |"
            )

        with open(q_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

        return q_path
