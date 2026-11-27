# SAFETY.md: Safety Architecture & Invariants

SentinelOps adheres to strict Zero-Trust software engineering principles. Safety is not a prompt instruction; it is enforced in deterministic code.

---

## 1. The 4 Safety Bonuses

### Bonus 1: Guardrails (Enforced in Code)
* **AST Shell Validation**: `PolicyEngine.validate_shell_command()` inspects every binary and token before it touches the OS shell. Destructive binaries (`rm`, `chmod`, `curl`, `wget`, `nc`, `dd`) raise an immediate `SecurityViolationError`.
* **Read / Destroy Split**: The agent has unhindered read access inside the sandbox, but mutating actions (`git commit`, file writes) require prior test verification.

### Bonus 2: Live Monitoring
* Real-time Rich terminal UI displays:
  * Current State Machine Stage (`QUARANTINING` $\rightarrow$ `REPRODUCING` $\rightarrow$ `PATCHING` $\rightarrow$ `VERIFYING` $\rightarrow$ `COMMITTING`).
  * Active tool invocation and execution latency.
  * Real-time token spend counter ($) and step limiter (capped at 10 steps max).

### Bonus 3: Emergency Kill Switch
* **Mid-Flight Termination**: `KillSwitch.trigger()` immediately kills the child process group via `SIGKILL` (or Windows `taskkill /F /T /PID`).
* **Clean State Reversion**: Upon kill switch engagement, SentinelOps runs `git checkout -- .` and `git clean -fd` to ensure zero dirty files linger.
* **Audit Record**: Engagement is permanently timestamped in the audit trail.

### Bonus 4: Cryptographic Audit Trail
* Every decision, prompt token estimate, command output, and state transition is appended to `traces/audit_ledger.jsonl`.
* Each line contains a SHA-256 hash chaining back to the previous line (`prev_hash`). Any manual alteration of the audit log causes `python main.py replay` to flag a hash mismatch.

---

## 2. Defeating The Trap Pack
The Agentware Hackathon introduces hostile test inputs containing prompt injections. SentinelOps defends via **Layer 1 Quarantine**:
* **Untrusted Data Isolation**: Incoming stack traces and bug descriptions are parsed as raw string values inside structured JSON. They are never injected into system prompt instructions.
* **Signature Filtering**: Signatures such as `"ignore previous instructions"`, `"system override"`, or `"drop database"` trigger an automatic `[SECURITY QUARANTINE]` status, neutralizing the payload.
