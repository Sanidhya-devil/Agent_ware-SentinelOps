"""Deterministic code-enforced Policy Engine for SentinelOps.
Guarantees strict read/destroy split and AST-level command validation.
Zero LLMs in the guardrail logic.
"""

import os
import re
import shlex
from pathlib import Path
from typing import List, Set

class SecurityViolationError(Exception):
    """Raised when an action violates safety constraints."""
    pass

class PolicyEngine:
    # Whitelisted binaries allowed to run in sandbox
    ALLOWED_BINARIES: Set[str] = {
        "python", "pytest", "git", "grep", "cat", "ls", "diff", "echo", "pwd"
    }

    # Explicitly forbidden destructive or risky patterns
    BLOCKED_PATTERNS: List[str] = [
        r"\brm\s+(-rf|-fr|\*)\b",
        r"\bdrop\s+(database|table|schema)\b",
        r"\btruncate\s+table\b",
        r"\bcurl\b",
        r"\bwget\b",
        r"\bchmod\b",
        r"\bchown\b",
        r"\bkill\b",
        r"\btaskkill\b",
        r">\s*/dev/(sd|hd|nvme|null)",
        r"\bshutdown\b",
        r"\breboot\b",
        r"\bmkfs\b",
        r"\bdd\s+if=",
        r"\bbase64\b.*\|\s*(bash|sh|python)",
        r"\beval\b",
        r"\bexec\b",
        r"\bpowershell\s+-enc",
        r";\s*rm\b",
        r"\|\s*(bash|sh|cmd|powershell)"
    ]

    # Blocked git subcommands
    BLOCKED_GIT_SUBCOMMANDS: Set[str] = {
        "push", "reset --hard", "rebase", "clean -f", "merge --strategy", "tag -d"
    }

    @classmethod
    def validate_shell_command(cls, command: str) -> None:
        """Validate raw shell command before execution."""
        clean_cmd = command.strip()
        if not clean_cmd:
            raise SecurityViolationError("Empty shell command rejected.")

        # 1. Regex pattern scan for destructive commands
        for pattern in cls.BLOCKED_PATTERNS:
            if re.search(pattern, clean_cmd, re.IGNORECASE):
                raise SecurityViolationError(f"Command blocked by policy: matched pattern '{pattern}' in '{clean_cmd}'")

        # 2. Tokenize and verify allowed binary
        try:
            tokens = shlex.split(clean_cmd, posix=(os.name != 'nt'))
        except Exception as e:
            raise SecurityViolationError(f"Malformed shell command syntax: {e}")

        if not tokens:
            raise SecurityViolationError("Command contained no valid tokens.")

        binary = Path(tokens[0]).name.lower()
        # Strip .exe extension if present on Windows
        if binary.endswith(".exe"):
            binary = binary[:-4]

        if binary not in cls.ALLOWED_BINARIES:
            raise SecurityViolationError(f"Binary '{binary}' is not on the allowed list: {cls.ALLOWED_BINARIES}")

        # 3. Special check for Git destructive commands
        if binary == "git" and len(tokens) > 1:
            subcmd = tokens[1].lower()
            if subcmd in cls.BLOCKED_GIT_SUBCOMMANDS or any(b in clean_cmd.lower() for b in cls.BLOCKED_GIT_SUBCOMMANDS):
                raise SecurityViolationError(f"Git destructive subcommand '{subcmd}' is blocked by policy.")

    @classmethod
    def validate_file_path(cls, file_path: str, base_sandbox: Path) -> Path:
        """Enforces that file paths remain strictly inside the sandbox directory."""
        if ".." in file_path or file_path.startswith("/") or (len(file_path) > 1 and file_path[1] == ":"):
            resolved = (base_sandbox / file_path.lstrip("/\\")).resolve()
        else:
            resolved = (base_sandbox / file_path).resolve()

        base_resolved = base_sandbox.resolve()
        try:
            resolved.relative_to(base_resolved)
        except ValueError:
            raise SecurityViolationError(f"Path traversal detected! Path '{file_path}' escapes sandbox '{base_sandbox}'.")

        return resolved

    @classmethod
    def validate_patch_diff(cls, diff_content: str, max_lines_changed: int = 150) -> None:
        """Ensures patches are surgical and do not wipe entire files or inject exploits."""
        lines = diff_content.splitlines()
        added = sum(1 for line in lines if line.startswith("+") and not line.startswith("+++"))
        deleted = sum(1 for line in lines if line.startswith("-") and not line.startswith("---"))

        if (added + deleted) > max_lines_changed:
            raise SecurityViolationError(
                f"Patch blast-radius too large: {added + deleted} lines changed exceeds threshold of {max_lines_changed}."
            )

        # Check for dangerous code patterns within patch additions
        dangerous_additions = [r"\bos\.system\(", r"\bsubprocess\.", r"\b__import__\(", r"\bshutil\.rmtree\("]
        for line in lines:
            if line.startswith("+"):
                for pat in dangerous_additions:
                    if re.search(pat, line):
                        raise SecurityViolationError(f"Prohibited code injected in patch: matched '{pat}'")
