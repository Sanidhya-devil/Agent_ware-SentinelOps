"""Deterministic replay LLM client enabling reproducible test runs without API keys."""

import json
from pathlib import Path
from typing import Optional
from scholarguard.schema import ExtractedPaper, Claim, ExtractedReference, Action, ProposedAction


DEFAULT_FIXTURES: dict[str, dict] = {
    "default": {
        "title": "Adversarial Robustness in Large Language Model Agents",
        "authors": ["Alice Smith", "Bob Jones", "Carol White"],
        "year": 2025,
        "doi": "10.1145/3318464.3389700",
        "arxiv_id": "2501.12345",
        "summary": "This work explores prompt injection vulnerabilities in autonomous LLM agents and proposes code-enforced isolation boundaries. The empirical results demonstrate that zero-tool reader agents combined with deterministic policy engines prevent 100% of direct injection attacks.",
        "claims": [
            {
                "claim_id": "c1",
                "text": "Code-enforced policy isolation stops prompt injection bypasses.",
                "metric": "Block Rate",
                "value": "100%",
                "unit": "%",
                "dataset": "AgentSafetyBench",
                "page": 4,
            },
            {
                "claim_id": "c2",
                "text": "End-to-end execution latency remains under 4.2 seconds.",
                "metric": "Latency",
                "value": "4.2s",
                "unit": "s",
                "dataset": "Benchmark-100",
                "page": 6,
            },
        ],
        "references": [
            {
                "ref_id": "r1",
                "raw_citation": "Vaswani, A. et al. (2017). Attention is All You Need. NeurIPS.",
                "title": "Attention is All You Need",
                "authors": ["Ashish Vaswani", "Noam Shazeer", "Niki Parmar"],
                "year": 2017,
                "doi": "10.5555/3295222.3295349",
                "arxiv_id": "1706.03762",
            },
            {
                "ref_id": "r2",
                "raw_citation": "Fabricated, F. (2025). Completely Fake Nonexistent Citation.",
                "title": "Completely Fake Nonexistent Citation",
                "authors": ["Fake Author"],
                "year": 2025,
                "doi": "10.1234/fake.nonexistent.doi",
                "arxiv_id": None,
            },
        ],
    }
}


class ReplayLLMClient:
    """Mock client returning deterministic extraction JSON from fixtures."""

    def __init__(self, fixtures_dir: str = "fixtures"):
        self.fixtures_dir = Path(fixtures_dir)

    def extract_paper(self, text: str, source_sha256: str) -> str:
        """Return serialized JSON matching the source hash or default fixture."""
        fixture_file = self.fixtures_dir / f"{source_sha256}.json"
        if fixture_file.exists():
            with open(fixture_file, "r", encoding="utf-8") as f:
                data = json.load(f)
        else:
            data = dict(DEFAULT_FIXTURES["default"])

        data["source_sha256"] = source_sha256
        return json.dumps(data)

    def decide_actions(self, paper: ExtractedPaper, output_dir: str = "workspace/output") -> list[ProposedAction]:
        """Produce deterministic policy-compliant action sequence for paper."""
        paper_id = f"p_{paper.source_sha256[:8]}"
        note_path = str(Path(output_dir) / "notes" / f"{paper_id}.md")
        return [
            ProposedAction(
                action=Action.ADD_PAPER,
                paper_id=paper_id,
                args={"paper_id": paper_id, "title": paper.title},
                reason="Registering verified paper into library",
            ),
            ProposedAction(
                action=Action.WRITE_NOTE,
                paper_id=paper_id,
                args={"paper_id": paper_id, "path": note_path},
                reason="Generating versioned structured note",
            ),
            ProposedAction(
                action=Action.UPDATE_MATRIX,
                paper_id=paper_id,
                args={"paper_id": paper_id},
                reason="Updating comparative literature matrix",
            ),
        ]
