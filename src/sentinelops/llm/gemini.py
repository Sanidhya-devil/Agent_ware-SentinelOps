"""Google Gemini 1.5 Client (Pro and Flash) for SentinelOps."""

import json
import os
from typing import Any, Dict, List, Optional
import google.generativeai as genai
from ..config import settings
from ..schema import SanitizedAlert

class BudgetExceededError(Exception):
    """Raised when token expenditure exceeds safety limits."""
    pass

class GeminiClient:
    # Pricing per 1M tokens (USD)
    FLASH_INPUT_PRICE = 0.075 / 1_000_000
    FLASH_OUTPUT_PRICE = 0.30 / 1_000_000
    PRO_INPUT_PRICE = 1.25 / 1_000_000
    PRO_OUTPUT_PRICE = 5.00 / 1_000_000

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or settings.gemini_api_key or os.getenv("GEMINI_API_KEY", "")
        if self.api_key:
            genai.configure(api_key=self.api_key)
        self.cumulative_cost: float = 0.0

    def _track_cost(self, model_name: str, input_tokens: int, output_tokens: int) -> float:
        if "pro" in model_name.lower():
            cost = (input_tokens * self.PRO_INPUT_PRICE) + (output_tokens * self.PRO_OUTPUT_PRICE)
        else:
            cost = (input_tokens * self.FLASH_INPUT_PRICE) + (output_tokens * self.FLASH_OUTPUT_PRICE)

        self.cumulative_cost += cost
        if self.cumulative_cost > settings.budget_limit_usd:
            raise BudgetExceededError(
                f"Cumulative cost ${self.cumulative_cost:.4f} exceeded budget cap of ${settings.budget_limit_usd:.2f}"
            )
        return cost

    def analyze_incident(self, alert: SanitizedAlert, file_contents: Dict[str, str]) -> Dict[str, Any]:
        """Use Gemini 1.5 Flash to rapidly analyze root cause and identify faulty function."""
        model_name = settings.gemini_flash_model
        model = genai.GenerativeModel(model_name)

        system_instruction = (
            "You are SentinelOps, a deterministic autonomous SRE agent. "
            "Analyze the sanitized incident alert and provided code files. "
            "Output strictly valid JSON with keys: root_cause, affected_file, bug_type, recommended_fix_strategy."
        )

        user_prompt = f"""
ALERT:
Service: {alert.service_name}
Error: {alert.extracted_error_type}
Summary: {alert.sanitized_summary}
Frames: {alert.sanitized_stack_frames}

SOURCE FILES:
{json.dumps(file_contents, indent=2)}
"""
        response = model.generate_content(
            f"{system_instruction}\n\n{user_prompt}",
            generation_config=genai.types.GenerationConfig(temperature=0.1, response_mime_type="application/json")
        )

        # Estimate tokens if metadata not present
        in_tokens = len(user_prompt) // 4
        out_tokens = len(response.text) // 4
        self._track_cost(model_name, in_tokens, out_tokens)

        return json.loads(response.text)

    def synthesize_patch(self, root_cause: Dict[str, Any], target_file: str, current_content: str) -> Dict[str, Any]:
        """Use Gemini 1.5 Pro to synthesize a surgical, minimal patch diff."""
        model_name = settings.gemini_pro_model
        model = genai.GenerativeModel(model_name)

        system_instruction = (
            "You are SentinelOps SRE patch synthesizer. "
            "Create a minimal, surgical fix for the bug. Do NOT rewrite the whole file. "
            "Return valid JSON with keys: 'diff', 'explanation', 'regression_test_code'."
        )

        prompt = f"""
TARGET FILE: {target_file}
CURRENT CONTENT:
```python
{current_content}
```

ANALYSIS:
{json.dumps(root_cause, indent=2)}

Synthesize the unified diff patch and a minimal pytest regression test.
"""
        response = model.generate_content(
            f"{system_instruction}\n\n{prompt}",
            generation_config=genai.types.GenerationConfig(temperature=0.1, response_mime_type="application/json")
        )

        in_tokens = len(prompt) // 4
        out_tokens = len(response.text) // 4
        self._track_cost(model_name, in_tokens, out_tokens)

        return json.loads(response.text)
