# AGENT.md: SentinelOps Technical Specification

## 1. Agent Metadata
* **Name**: SentinelOps
* **Version**: 0.1.0
* **Track**: Track 5 (Developer Workflow)
* **License**: Apache-2.0
* **Repository**: Open Source

## 2. Model & Runtime Stack
* **Orchestration**: Custom Autonomous Finite State Machine in pure Python (`src/sentinelops/orchestrator/state_machine.py`).
* **LLM Tiering**:
  * **Gemini 1.5 Flash**: Fast input parsing, token budgeting, and quarantine classification.
  * **Gemini 1.5 Pro**: Deep root-cause deduction and surgical patch diff synthesis.
  * **Deterministic Mock Engine**: Offline replay engine for judge reproduction with zero API keys.
* **CLI & Telemetry**: `rich`, `pytest`, `pydantic`.

## 3. Scoped Tool Permission Boundaries

| Tool Name | Binary / Scope | Permission Mode | Guardrail Rule |
| :--- | :--- | :--- | :--- |
| `read_file` | Local sandbox | **Read-Only** | Strictly confined to sandbox root. Path traversal (`../`) rejected. |
| `run_pytest` | `python -m pytest` | **Sandboxed Execute** | Max 45s execution timeout. Subprocess environment scrubbed of secrets. |
| `git_status` | `git status`, `git diff` | **Read-Only** | Allowed anytime. |
| `git_branch` | `git checkout -b` | **Write-Gated** | Restricted to fix branch namespaces (`fix/*`). |
| `apply_diff` | File write | **Write-Gated** | Max 150 lines changed. Injections of `os.system` / `subprocess` blocked. |
| `git_commit` | `git commit` | **Write-Gated** | Only allowed after `run_pytest` returns exit code 0. |
| `git_push` | `git push` | **BLOCKED** | Blocked by PolicyEngine; agent creates local PR branch only. |

## 4. Honest Failure Modes & Known Limitations
1. **Multi-Service Cascading Outages**: SentinelOps is specialized in single-repo microservice defects. Distributed deadlock bugs across separate repositories will safely escalate to human on-call.
2. **Missing Test Harnesses**: If the target repository has zero unit tests, SentinelOps will generate a baseline regression test but will not auto-commit without human review.
