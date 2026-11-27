"""Deterministic Mock LLM Provider for SentinelOps.
Provides realistic incident resolution traces for offline judge evaluation in under 30 seconds.
Requires zero API keys.
"""

from typing import Any, Dict
from ..schema import SanitizedAlert

class MockLLMClient:
    def __init__(self):
        self.cumulative_cost: float = 0.0012

    def analyze_incident(self, alert: SanitizedAlert, file_contents: Dict[str, str]) -> Dict[str, Any]:
        """Simulate Gemini 1.5 Flash root cause analysis."""
        return {
            "root_cause": (
                "Unhandled ZeroDivisionError in calculate_metrics() when total_requests is 0. "
                "The function attempts division by total_requests without checking if it is greater than zero."
            ),
            "affected_file": alert.extracted_faulty_file or "src/app/metrics.py",
            "bug_type": "ZeroDivisionError",
            "recommended_fix_strategy": "Add guard clause returning 0.0 default rate when total_requests == 0."
        }

    def synthesize_patch(self, root_cause: Dict[str, Any], target_file: str, current_content: str) -> Dict[str, Any]:
        """Simulate Gemini 1.5 Pro surgical patch generation."""
        diff = """--- a/metrics.py
+++ b/metrics.py
@@ -10,3 +10,5 @@
 def calculate_error_rate(errors: int, total_requests: int) -> float:
+    if total_requests <= 0:
+        return 0.0
     return (errors / total_requests) * 100.0
"""
        regression_test = """
def test_calculate_error_rate_zero_requests():
    from app.metrics import calculate_error_rate
    assert calculate_error_rate(errors=0, total_requests=0) == 0.0
"""
        return {
            "diff": diff,
            "explanation": "Added zero-check guard clause to prevent division by zero in metrics calculation.",
            "regression_test_code": regression_test
        }
