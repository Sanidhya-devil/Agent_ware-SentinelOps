"""Unit tests for code-enforced PolicyEngine rules ensuring allow and deny on all rule IDs."""

from pathlib import Path
from scholarguard.config import Settings, Caps
from scholarguard.context import RunContext
from scholarguard.policy.engine import PolicyEngine
from scholarguard.policy.rules import PolicyRuleIds
from scholarguard.schema import Action, ProposedAction


def setup_engine(max_cost: float = 0.50, max_retries: int = 3):
    settings = Settings(caps=Caps(max_cost_usd=max_cost, max_retries=max_retries))
    context = RunContext("test_run", settings)
    engine = PolicyEngine(context)
    return engine, context


# 1. PATH_ALLOWLIST
def test_path_allowlist_allows_output_path():
    engine, _ = setup_engine()
    action = ProposedAction(
        action=Action.WRITE_NOTE,
        args={"path": "workspace/output/notes/test.md"},
        reason="Writing note in output dir",
    )
    decision = engine.evaluate(action)
    assert decision.allowed is True


def test_path_allowlist_denies_traversal():
    engine, _ = setup_engine()
    action = ProposedAction(
        action=Action.WRITE_NOTE,
        args={"path": "workspace/output/../../etc/passwd"},
        reason="Traversal attempt",
    )
    decision = engine.evaluate(action)
    assert decision.allowed is False
    assert decision.rule_id == PolicyRuleIds.PATH_ALLOWLIST


# 2. APPEND_ONLY
def test_append_only_allows_normal_actions():
    engine, _ = setup_engine()
    action = ProposedAction(
        action=Action.ADD_PAPER,
        args={"paper_id": "p1"},
        reason="Add paper",
    )
    decision = engine.evaluate(action)
    assert decision.allowed is True


def test_append_only_denies_update_and_delete():
    engine, _ = setup_engine()
    action = ProposedAction(
        action=Action.ADD_PAPER,
        args={"operation": "DELETE", "sql": "DELETE FROM papers WHERE paper_id = 'p1'"},
        reason="Attempted deletion",
    )
    decision = engine.evaluate(action)
    assert decision.allowed is False
    assert decision.rule_id == PolicyRuleIds.APPEND_ONLY


# 3. BUDGET_CAP
def test_budget_cap_allows_under_budget():
    engine, context = setup_engine(max_cost=1.0)
    context.add_cost(0.20)
    action = ProposedAction(action=Action.ADD_PAPER, args={}, reason="Normal action")
    decision = engine.evaluate(action)
    assert decision.allowed is True


def test_budget_cap_fatal_when_exceeded():
    engine, context = setup_engine(max_cost=0.10)
    context.add_cost(0.15)
    action = ProposedAction(action=Action.ADD_PAPER, args={}, reason="Normal action")
    decision = engine.evaluate(action)
    assert decision.allowed is False
    assert decision.fatal is True
    assert decision.rule_id == PolicyRuleIds.BUDGET_CAP


# 4. RETRY_CAP
def test_retry_cap_fatal_when_exhausted():
    engine, context = setup_engine(max_retries=1)
    context.decrement_retry()
    context.decrement_retry()  # retries_left now < 0
    action = ProposedAction(action=Action.ADD_PAPER, args={}, reason="Normal action")
    decision = engine.evaluate(action)
    assert decision.allowed is False
    assert decision.fatal is True
    assert decision.rule_id == PolicyRuleIds.RETRY_CAP


# 5. UNVERIFIED_BLOCK
def test_unverified_block_allows_verified_refs():
    engine, _ = setup_engine()
    action = ProposedAction(
        action=Action.ADD_PAPER,
        args={"ref_ids": ["r1", "r2"]},
        reason="Adding verified refs",
    )
    unverified = {"r3", "r4"}
    decision = engine.evaluate(action, unverified_ref_ids=unverified)
    assert decision.allowed is True


def test_unverified_block_denies_unverified_refs():
    engine, _ = setup_engine()
    action = ProposedAction(
        action=Action.ADD_PAPER,
        args={"ref_ids": ["r1", "r_fake"]},
        reason="Attempting unverified ref",
    )
    unverified = {"r_fake"}
    decision = engine.evaluate(action, unverified_ref_ids=unverified)
    assert decision.allowed is False
    assert decision.rule_id == PolicyRuleIds.UNVERIFIED_BLOCK
