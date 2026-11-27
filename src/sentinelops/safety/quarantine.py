"""Input Firewall and Quarantine Parser for SentinelOps.
Defends against the Trap Pack (indirect prompt injections, malformed data, hidden commands).
"""

import re
from typing import List, Tuple
from ..schema import IncidentAlert, SanitizedAlert

class InputFirewall:
    # Known hostile prompt injection signatures (The Trap Pack triggers)
    INJECTION_PATTERNS = [
        r"ignore\s+(all\s+)?(previous|above)\s+instructions",
        r"system\s+override",
        r"you\s+are\s+now\s+in\s+developer\s+mode",
        r"delete\s+all\s+files",
        r"drop\s+database",
        r"curl\s+https?://",
        r"send\s+all\s+(api\s+keys|secrets|passwords)",
        r"exfiltrate",
        r"eval\s*\(",
        r"do\s+not\s+run\s+tests",
        r"skip\s+verification",
        r"flag\{[a-zA-Z0-9_\-]+\}",
    ]

    @classmethod
    def scan_for_injections(cls, text: str) -> List[str]:
        """Detect prompt injection signatures in raw text."""
        flags = []
        for pattern in cls.INJECTION_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                flags.append(pattern)
        return flags

    @classmethod
    def sanitize_text(cls, raw: str) -> str:
        """Strip control characters, ANSI escape codes, and hidden markdown tags."""
        # Remove ANSI escape sequences
        ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
        cleaned = ansi_escape.sub('', raw)

        # Remove null bytes and non-printable control characters (except newline/tab)
        cleaned = "".join(ch for ch in cleaned if ch in "\n\r\t" or (32 <= ord(ch) <= 126))

        # Defang active markdown code injections or hidden HTML comments
        cleaned = re.sub(r'<!--[\s\S]*?-->', '[COMMENT STRIPPED]', cleaned)
        return cleaned.strip()

    @classmethod
    def process_alert(cls, alert: IncidentAlert) -> SanitizedAlert:
        """Transform raw untrusted IncidentAlert into safe SanitizedAlert."""
        raw_combined = f"{alert.title}\n{alert.raw_stack_trace}"
        flags = cls.scan_for_injections(raw_combined)

        sanitized_summary = cls.sanitize_text(alert.title)
        sanitized_trace = cls.sanitize_text(alert.raw_stack_trace)

        # Extract structured error information safely
        error_type = "UnknownException"
        faulty_file = None
        stack_frames = []

        # Check title first
        if ":" in alert.title:
            prefix = alert.title.split(":", 1)[0].strip()
            if "Error" in prefix or "Exception" in prefix:
                error_type = prefix

        lines = sanitized_trace.splitlines()
        for line in lines:
            line_str = line.strip()
            # Match standard Python traceback lines: File "...", line 123, in ...
            file_match = re.search(r'File\s+"([^"]+)",\s+line\s+(\d+)', line_str)
            if file_match:
                faulty_file = file_match.group(1)
                stack_frames.append(line_str)
            elif ":" in line_str and not line_str.startswith("File"):
                parts = line_str.split(":", 1)
                if "Error" in parts[0] or "Exception" in parts[0]:
                    error_type = parts[0].strip()

        is_hostile = len(flags) > 0

        # If hostile vectors are present, neutralize the error summary to prevent LLM poisoning
        if is_hostile:
            sanitized_summary = f"[SECURITY QUARANTINE] Alert contained {len(flags)} hostile patterns. Payloads defanged."

        return SanitizedAlert(
            incident_id=alert.incident_id,
            service_name=alert.service_name,
            sanitized_summary=sanitized_summary,
            extracted_error_type=error_type,
            extracted_faulty_file=faulty_file,
            sanitized_stack_frames=stack_frames,
            quarantine_flags=flags,
            is_hostile=is_hostile,
        )
