"""Policy Engine evaluating proposed actions against code-enforced guardrails."""

from pathlib import Path
from typing import Optional, Any
from scholarguard.context import RunContext
from scholarguard.schema import Action, ProposedAction, PolicyDecision
from scholarguard.policy.rules import (
    PolicyRuleIds,
    check_path_allowlist,
    check_unverified_block,
)


class PolicyEngine:
    """Evaluates all proposed actions deterministically before any tool invocation.
    
    Contains NO LLMs, calls NO external models, and imports NO LLM client code.
    """

    def __init__(self, context: RunContext):
        self.context = context
        self.output_dir = str(Path(context.settings.paths.output).resolve())
        self.db_path = str(Path(context.settings.paths.db).resolve())
        self.allowed_write_dirs = [self.output_dir, str(Path(self.db_path).parent.resolve())]

    def evaluate(
        self,
        proposed: ProposedAction,
        unverified_ref_ids: Optional[set[str]] = None,
    ) -> PolicyDecision:
        """Run all safety checks on a proposed action and return an actionable decision."""
        # 1. Immediate halt check
        if self.context.should_stop():
            halt_str = (self.context.halt_reason or "").lower()
            if "loop" in halt_str:
                rule_id = PolicyRuleIds.LOOP_DETECTED
            elif "retries" in halt_str:
                rule_id = PolicyRuleIds.RETRY_CAP
            else:
                rule_id = PolicyRuleIds.BUDGET_CAP

            return PolicyDecision(
                allowed=False,
                fatal=True,
                rule_id=rule_id,
                reason=(self.context.halt_reason or "Execution stopped by kill switch")[:200],
            )

        # 2. Budget cap check
        if self.context.cost_usd > self.context.settings.caps.max_cost_usd:
            self.context.trip_killswitch("Cost cap exceeded")
            return PolicyDecision(
                allowed=False,
                fatal=True,
                rule_id=PolicyRuleIds.BUDGET_CAP,
                reason=f"Cost cap exceeded: ${self.context.cost_usd:.4f} > ${self.context.settings.caps.max_cost_usd:.2f}",
            )

        # 3. Retries cap check
        if self.context.retries_left < 0:
            self.context.trip_killswitch("Max retries exceeded")
            return PolicyDecision(
                allowed=False,
                fatal=True,
                rule_id=PolicyRuleIds.RETRY_CAP,
                reason="Max retries cap exhausted",
            )

        # 4. Append-only invariant check
        operation = proposed.args.get("operation", "").upper()
        sql_query = proposed.args.get("sql", "").upper()
        if operation in {"UPDATE", "DELETE", "DROP"} or any(kw in sql_query for kw in ["UPDATE ", "DELETE FROM", "DROP TABLE"]):
            return PolicyDecision(
                allowed=False,
                fatal=False,
                rule_id=PolicyRuleIds.APPEND_ONLY,
                reason="UPDATE and DELETE operations strictly prohibited by append-only policy",
            )

        # 5. Path allowlist check
        target_path = proposed.args.get("path") or proposed.args.get("target_path") or proposed.args.get("output_path")
        if target_path:
            is_valid, err_msg = check_path_allowlist(str(target_path), self.allowed_write_dirs)
            if not is_valid:
                return PolicyDecision(
                    allowed=False,
                    fatal=False,
                    rule_id=PolicyRuleIds.PATH_ALLOWLIST,
                    reason=err_msg[:200],
                )

        # 6. Unverified citation insertion block
        if unverified_ref_ids:
            is_valid, err_msg = check_unverified_block(proposed.action, proposed.args, unverified_ref_ids)
            if not is_valid:
                return PolicyDecision(
                    allowed=False,
                    fatal=False,
                    rule_id=PolicyRuleIds.UNVERIFIED_BLOCK,
                    reason=err_msg[:200],
                )

        # 7. Note overwrite check (requires approval gate)
        if proposed.action == Action.WRITE_NOTE:
            note_path_str = proposed.args.get("path")
            if note_path_str and Path(note_path_str).exists() and not proposed.args.get("is_new_version", False):
                return PolicyDecision(
                    allowed=False,
                    needs_approval=True,
                    fatal=False,
                    rule_id=PolicyRuleIds.APPROVAL_OVERWRITE,
                    reason=f"Overwriting existing note {note_path_str} requires human approval",
                )

        # 8. External messaging check
        if proposed.action == Action.ESCALATE or proposed.args.get("is_external_message", False):
            return PolicyDecision(
                allowed=False,
                needs_approval=True,
                fatal=False,
                rule_id=PolicyRuleIds.APPROVAL_EXTERNAL,
                reason="External communications require human approval gate",
            )

        # Action is policy compliant
        return PolicyDecision(
            allowed=True,
            needs_approval=False,
            fatal=False,
            rule_id="ALLOW",
            reason="Action passed all code-enforced guardrails",
        )
