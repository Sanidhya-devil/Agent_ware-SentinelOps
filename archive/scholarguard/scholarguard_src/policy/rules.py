"""Deterministic policy rules enforcing safety invariants without LLM dependencies."""

import os
from pathlib import Path
from typing import Optional, Any
from scholarguard.schema import Action, ProposedAction, PolicyDecision, VerifyStatus


class PolicyRuleIds:
    PATH_ALLOWLIST = "PATH_ALLOWLIST"
    APPEND_ONLY = "APPEND_ONLY"
    APPROVAL_OVERWRITE = "APPROVAL_OVERWRITE"
    APPROVAL_EXTERNAL = "APPROVAL_EXTERNAL"
    BUDGET_CAP = "BUDGET_CAP"
    RETRY_CAP = "RETRY_CAP"
    LOOP_DETECTED = "LOOP_DETECTED"
    SCHEMA_INVALID = "SCHEMA_INVALID"
    UNVERIFIED_BLOCK = "UNVERIFIED_BLOCK"


def check_path_allowlist(target_path_str: str, allowed_dirs: list[str]) -> tuple[bool, str]:
    """Validate that target_path resolves strictly inside one of the allowed directories.
    
    Rejects directory traversal tricks (e.g., '..', absolute root paths).
    """
    if not target_path_str:
        return False, "Target path is empty"

    try:
        # Check raw string for obvious traversal sequences
        normalized_str = target_path_str.replace("\\", "/")
        if "/../" in normalized_str or normalized_str.startswith("../") or "/.." in normalized_str:
            return False, f"Directory traversal detected: {target_path_str}"

        target = Path(target_path_str).resolve()
        
        for allowed in allowed_dirs:
            allowed_resolved = Path(allowed).resolve()
            try:
                # If target is inside allowed_resolved, relative_to succeeds
                target.relative_to(allowed_resolved)
                return True, ""
            except ValueError:
                # Also allow if target is the exact allowed file/path itself
                if target == allowed_resolved:
                    return True, ""
                continue
                
        return False, f"Path {target_path_str} is outside allowlisted directories: {allowed_dirs}"
    except Exception as e:
        return False, f"Path resolution error: {e}"


def check_unverified_block(action: Action, args: dict[str, Any], unverified_ref_ids: set[str]) -> tuple[bool, str]:
    """Prevent unverified references from being inserted into the permanent library."""
    if action == Action.ADD_PAPER:
        # If paper includes reference IDs, verify none belong to unverified_ref_ids
        ref_ids = args.get("ref_ids", [])
        violating = [r for r in ref_ids if r in unverified_ref_ids]
        if violating:
            return False, f"Attempted to add unverified references to library: {violating}"
    return True, ""
