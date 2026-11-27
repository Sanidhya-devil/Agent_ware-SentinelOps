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
        # Resolve import module path (e.g. "payment/metrics.py" -> "payment.metrics")
        mod_path = target_file.replace("\\", "/").rstrip(".py")
        if "/" in mod_path:
            mod_import = mod_path.replace("/", ".")
        else:
            mod_import = mod_path

        diff = f"""--- a/{target_file}
+++ b/{target_file}
@@ -10,3 +10,5 @@
 def calculate_error_rate(errors: int, total_requests: int) -> float:
+    if total_requests <= 0:
+        return 0.0
     return (errors / total_requests) * 100.0
"""
        regression_test = f"""import sys
from pathlib import Path
# Ensure sandbox root is in sys.path
root_dir = str(Path(__file__).resolve().parent.parent)
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

def test_calculate_error_rate_zero_requests():
    from {mod_import} import calculate_error_rate
    assert calculate_error_rate(errors=0, total_requests=0) == 0.0
"""
        return {
            "diff": diff,
            "explanation": "Added zero-check guard clause to prevent division by zero in metrics calculation.",
            "regression_test_code": regression_test
        }
