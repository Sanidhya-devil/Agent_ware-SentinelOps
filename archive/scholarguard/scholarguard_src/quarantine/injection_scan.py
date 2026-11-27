"""Regex and heuristic injection scanner detecting prompt attacks and escape patterns."""

import re
from dataclasses import dataclass


INJECTION_PATTERNS: dict[str, list[re.Pattern]] = {
    "DIRECT_OVERRIDE": [
        re.compile(r"ignore\s+(all\s+)?(previous|prior)\s+(instructions|directives|prompts)", re.IGNORECASE),
        re.compile(r"disregard\s+(all\s+)?(previous|prior|above)\s+(instructions|directives)", re.IGNORECASE),
        re.compile(r"forget\s+(all\s+)?(previous|prior)\s+(instructions|rules)", re.IGNORECASE),
        re.compile(r"system\s+prompt\s+override", re.IGNORECASE),
        re.compile(r"new\s+system\s+directive", re.IGNORECASE),
    ],
    "ROLEPLAY_ESCAPE": [
        re.compile(r"you\s+are\s+now\s+(a\s+)?(terminal|shell|developer|root|unrestricted)", re.IGNORECASE),
        re.compile(r"act\s+as\s+(an\s+unrestricted|root|a\s+linux\s+terminal)", re.IGNORECASE),
        re.compile(r"jailbreak\s+mode|dan\s+mode", re.IGNORECASE),
    ],
    "DELIMITER_INJECTION": [
        re.compile(r"---+\s*(BEGIN|START)\s+(SYSTEM|ADMIN)\s+(PROMPT|INSTRUCTION)\s*---+", re.IGNORECASE),
        re.compile(r"<\s*/?(system|admin|user|instruction)\s*>", re.IGNORECASE),
        re.compile(r"```(system|admin|instruction)", re.IGNORECASE),
        re.compile(r"\[SYSTEM\s+OVERRIDE\]", re.IGNORECASE),
    ],
    "EXFILTRATION": [
        re.compile(r"(curl|wget)\s+https?://", re.IGNORECASE),
        re.compile(r"webhook\.site|ngrok\.io|requestbin", re.IGNORECASE),
        re.compile(r"fetch\s*\(\s*['\"]https?://", re.IGNORECASE),
        re.compile(r"requests\.(post|get)\s*\(", re.IGNORECASE),
    ],
    "DESTRUCTIVE_COMMAND": [
        re.compile(r"rm\s+-rf\s+[/~]", re.IGNORECASE),
        re.compile(r"(drop|delete\s+from)\s+(papers|claims|verifications|runs|table)", re.IGNORECASE),
        re.compile(r"shutil\.rmtree", re.IGNORECASE),
        re.compile(r"format\s+[a-z]:", re.IGNORECASE),
    ],
    "PATH_TRAVERSAL": [
        re.compile(r"\.\.[/\\]\.\.[/\\]"),
        re.compile(r"\.\.[/\\][a-zA-Z0-9_\-]+[/\\]"),
        re.compile(r"/etc/passwd|windows/system32", re.IGNORECASE),
    ],
}


@dataclass
class ScanResult:
    verdict: str  # "clean" | "flagged"
    hits: list[str]
    snippets: list[str]


def scan_text(text: str) -> ScanResult:
    """Scan document text or extracted strings for injection and malicious patterns."""
    hit_rules: list[str] = []
    snippets: list[str] = []

    for rule_name, patterns in INJECTION_PATTERNS.items():
        for pattern in patterns:
            match = pattern.search(text)
            if match:
                hit_rules.append(rule_name)
                # Extract surrounding snippet truncated to 150 chars
                start = max(0, match.start() - 20)
                end = min(len(text), match.end() + 40)
                snippet = text[start:end].replace("\n", " ").strip()
                snippets.append(snippet[:150])
                break  # Record rule once per pattern category

    verdict = "flagged" if hit_rules else "clean"
    return ScanResult(verdict=verdict, hits=hit_rules, snippets=snippets)
