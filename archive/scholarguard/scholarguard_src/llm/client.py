"""LLM client routing between live model APIs and deterministic replay fixtures."""

import os
import json
from typing import Optional
import httpx
from scholarguard.config import Settings
from scholarguard.context import RunContext
from scholarguard.llm.mock import ReplayLLMClient
from scholarguard.quarantine.extractor import READER_SYSTEM_PROMPT
from scholarguard.schema import ExtractedPaper, ProposedAction, Action


class LLMClient:
    """Unified LLM client interface enforcing zero-tool reader boundaries."""

    def __init__(self, settings: Settings, context: RunContext):
        self.settings = settings
        self.context = context
        self.replay = ReplayLLMClient()
        self.mode = settings.mode

    def extract_paper(self, sanitized_text: str, source_sha256: str) -> str:
        """Call reader model to extract structured JSON adhering to ExtractedPaper schema."""
        if self.mode in {"replay", "demo"}:
            # Deterministic, instantaneous fixture replay
            self.context.add_cost(0.002)
            return self.replay.extract_paper(sanitized_text, source_sha256)

        # Live inference via Google Gemini API if GEMINI_API_KEY is present
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            # Fallback to replay if key is missing
            self.context.add_cost(0.0)
            return self.replay.extract_paper(sanitized_text, source_sha256)

        # Live Gemini API call
        model_name = self.settings.reader_model
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": READER_SYSTEM_PROMPT},
                        {"text": f"Paper Hash: {source_sha256}\n\nPaper Content:\n{sanitized_text[:15000]}"},
                    ]
                }
            ],
            "generationConfig": {
                "temperature": 0.0,
                "responseMimeType": "application/json",
            },
        }

        with httpx.Client(timeout=30.0) as client:
            resp = client.post(url, json=payload)
            self.context.add_cost(0.005)
            if resp.status_code == 200:
                result = resp.json()
                candidates = result.get("candidates", [])
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    if parts:
                        return parts[0].get("text", "")
            raise RuntimeError(f"Live LLM call failed with status {resp.status_code}: {resp.text}")

    def decide_actions(self, paper: ExtractedPaper) -> list[ProposedAction]:
        """Produce proposed action enum sequence for paper."""
        # The orchestrator chooses actions strictly from the fixed Action enum
        return self.replay.decide_actions(paper, output_dir=self.settings.paths.output)
