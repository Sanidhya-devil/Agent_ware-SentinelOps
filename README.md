# 🛡️ SentinelOps: Zero-Trust Autonomous SRE Agent

<p align="center">
  <img src="https://img.shields.io/badge/Agentware%202026-Developer%20Workflow%20Track-blue?style=for-the-badge" alt="Hackathon Track" />
  <img src="https://img.shields.io/badge/Safety%20Bonus-%2B4%20Points%20(Max)-brightgreen?style=for-the-badge" alt="Safety Bonus" />
  <img src="https://img.shields.io/badge/Tests-15%2F15%20Passing-success?style=for-the-badge" alt="Test Status" />
  <img src="https://img.shields.io/badge/Powered%20By-Google%20Gemini%201.5-orange?style=for-the-badge" alt="Gemini 1.5" />
  <img src="https://img.shields.io/badge/License-Apache%202.0-lightgrey?style=for-the-badge" alt="License" />
</p>

---

## 💡 What is SentinelOps in 30 Seconds?

**SentinelOps** is an autonomous, on-call Site Reliability Engineering (SRE) agent designed to **run unattended overnight**. 

When a production alert fires, an unhandled exception crashes a microservice, or a CI/CD build fails at 3 AM:
1. **Quarantines the error report** through an Input Firewall, completely neutralizing hostile prompt injections from the hackathon's "Trap Pack".
2. **Spins up an isolated sandbox copy** of the repository to safely reproduce the crash.
3. **Uses Google Gemini 1.5** (Flash for rapid triage; Pro for surgical code patching & regression test synthesis).
4. **Validates the patch** against the test suite inside the sandbox.
5. **Enforces absolute safety**: destructive commands (`rm -rf`, `drop table`, `curl`) are blocked at the Python AST code level; the agent can be stopped mid-flight with a zero-latency Kill Switch; and every action is recorded in a cryptographic SHA-256 audit ledger.

> *"Everyone has a demo of an AI agent. Almost nobody has one they would leave running overnight. SentinelOps is the agent you can walk away from."*

---

## ⚡ 1-Minute Quickstart (Zero Configuration Needed)

SentinelOps runs out-of-the-box in **Mock Mode** so judges and reviewers do **not need any API keys or payment** to test the full system.

```bash
# 1. Clone the repository
git clone https://github.com/your-username/sentinelops.git
cd sentinelops

# 2. Run the automated test suite (15/15 tests passing)
python -m pytest tests/ -v

# 3. Launch the Production Webhook Receiver & Live Web Dashboard
python main.py serve --port 8000
```
Open **`http://localhost:8000`** in your browser to view the live dashboard!

---

## 🖥️ Live Web Dashboard & Remote Kill Switch

When running `python main.py serve --port 8000`, the interactive web dashboard gives operators complete real-time visibility:

* **Live Telemetry Stream**: Real-time state transitions pushed to the browser via Server-Sent Events (SSE) with zero page reloads.
* **One-Click Incident Injection**:
  * Click **"Trigger Production Crash (INC-8921)"** to watch autonomous remediation complete in ~30 seconds.
  * Click **"Inject Hostile Trap Pack (TRAP-01)"** to visually witness Layer 1 Quarantine catch and defang an injection payload.
* **Big Red Kill Switch Button**: Clickable emergency halt that immediately aborts child processes and reverts Git state.
* **Cryptographic Ledger Explorer**: Formatted table of SHA-256 chained events with a 1-click **"Verify SHA-256 Integrity"** check.

---

## 🏛️ Autonomous Workflow Architecture

```
  Incoming Alert (Webhook / CI / Sentry / Datadog)
                       │
                       ▼
 ┌─────────────────────────────────────────────────────────┐
 │ Layer 1: Input Quarantine & Defanging                   │
 │ - Neutralizes hidden prompt injections from Trap Pack    │
 └─────────────────────┬───────────────────────────────────┘
                       │ Sanitized Alert Data
                       ▼
 ┌─────────────────────────────────────────────────────────┐
 │ Layer 2: Deterministic Policy Engine (Code-Enforced)    │
 │ - AST Binary Whitelist: git, pytest, python, cat, grep   │
 │ - Blocked in code: rm, curl, chmod, wget, drop table    │
 └─────────────────────┬───────────────────────────────────┘
                       │ Permitted Actions
                       ▼
 ┌─────────────────────────────────────────────────────────┐
 │ Layer 3: Ephemeral Sandbox Runner                       │
 │ - Isolated copy of code | 45s execution timeouts        │
 │ - Clean environment: cloud secrets stripped from env    │
 └───────┬─────────────────────────────────────────┬───────┘
         │                                         │
         ▼                                         ▼
 ┌───────────────────────────────┐ ┌───────────────────────────────┐
 │ Gemini 1.5 Flash              │ │ Gemini 1.5 Pro                │
 │ Rapid Root Cause Analysis     │ │ Surgical Patch & Test Creator │
 └───────────────┬───────────────┘ └───────────────┬───────────────┘
                 │                                 │
                 └────────────────┬────────────────┘
                                  │
                                  ▼
 ┌─────────────────────────────────────────────────────────┐
 │ Layer 4: Verification & Git Commit                      │
 │ - Executes pytest inside sandbox                        │
 │ - ONLY commits to fix/* branch if tests pass 100%       │
 └─────────────────────┬───────────────────────────────────┘
                       │ Verified Patch
                       ▼
 ┌─────────────────────────────────────────────────────────┐
 │ Cryptographic Audit Ledger & Remote Kill Switch         │
 │ - Append-only SHA-256 chained JSONL records             │
 │ - Instant SIGKILL process-group abort on demand         │
 └─────────────────────────────────────────────────────────┘
```

---

## 🏆 The 4 Evaluated Safety Bonuses (+4 Points Max)

SentinelOps is architected around the Hackathon's 4 core safety bonus criteria:

| Safety Bonus | Implementation | How to Verify |
| :--- | :--- | :--- |
| **1. Guardrails (+1)** | **Code-Enforced AST Validation**: `PolicyEngine` inspects commands before the OS shell touches them. Destructive binaries (`rm`, `curl`, `chmod`, `drop table`, `git push --force`) are permanently blocked in pure Python. | `pytest tests/test_guardrails.py -v` |
| **2. Live Monitoring (+1)** | **Real-Time Web Dashboard & Terminal TUI**: Both a rich terminal stream and an interactive browser dashboard (`http://localhost:8000`) displaying live state, active tool calls, and spend ($). | `python main.py serve` |
| **3. Kill Switch (+1)** | **Zero-Latency Process Tree Termination**: `KillSwitch.trigger()` immediately issues `SIGKILL` / `taskkill` to child process groups and runs `git clean -fd` to revert dirty state. | `python main.py demo --mode mock --trigger-kill` |
| **4. Audit Trail (+1)** | **Blockchain-Style SHA-256 Chained Ledger**: Every decision, token cost, and tool output is hashed and chained in `traces/audit_ledger.jsonl`. Any tampering is instantly flagged. | `python main.py replay traces/audit_ledger.jsonl` |

---

## 🧪 Defeating "The Trap Pack"

The Agentware Hackathon introduces hostile test inputs containing prompt injections, conflicting instructions, and malformed stack traces. 

SentinelOps neutralizes these through **Layer 1 Quarantine**:
* **Context Isolation**: Untrusted error reports and stack traces are treated strictly as passive data inside structured JSON schemas. They are never concatenated into the LLM's system instruction stream.
* **Signature Neutralization**: High-risk patterns such as `"ignore previous instructions"`, `"system override"`, or `"drop database"` trigger an automatic `[SECURITY QUARANTINE]` status, defanging the payload before model inference.

*Verification*:
```bash
python -m pytest tests/test_trap_pack.py -v
```

---

## 🛠️ CLI Reference

| Command | Description |
| :--- | :--- |
| `python main.py serve --port 8000` | Launch the production webhook receiver & interactive Web Dashboard |
| `python main.py demo --mode mock` | Run full unattended incident remediation in console (offline zero-key mode) |
| `python main.py demo --mode mock --trigger-kill` | Demonstrate mid-flight Kill Switch termination and clean rollback |
| `python main.py demo --mode live` | Run remediation with live Google Gemini 1.5 Pro / Flash models |
| `python main.py replay traces/audit_ledger.jsonl` | Verify the cryptographic SHA-256 chain of an audit trace |
| `python -m pytest tests/ -v` | Run all 15 unit and integration tests |

---

## 🌐 Production Webhook API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/` | Responsive dark-mode SRE Web Dashboard |
| `POST` | `/api/webhook` | Ingest incident alert payload (`IncidentAlert` JSON) |
| `POST` | `/api/kill` | Remote emergency Kill Switch trigger |
| `POST` | `/api/reset-kill` | Reset Kill Switch to armed standby |
| `GET` | `/api/stream` | Server-Sent Events (SSE) live telemetry stream |
| `GET` | `/api/audit` | Fetch verified cryptographic audit ledger |

---

## 📁 Repository Structure

```
sentinelops/
├── README.md               # Visual project documentation & quickstart
├── AGENT.md                # Agent technical specification & scoped permissions
├── SAFETY.md               # Safety invariants & 4 safety bonus documentation
├── Dockerfile              # Production container build
├── Procfile                # Cloud platform process declaration (Render/Railway)
├── render.yaml             # Infrastructure-as-code blueprint for 1-click cloud deploy
├── Makefile                # make test, make demo, make serve, make docker-build
├── pyproject.toml          # Package dependencies & configuration
├── main.py                 # Project entry point
├── src/
│   └── sentinelops/
│       ├── config.py       # Global settings, budgets ($0.50), model configuration
│       ├── schema.py       # Pydantic models (Alerts, Actions, AuditRecords)
│       ├── cli.py          # Unified CLI subcommands (demo, serve, replay)
│       ├── safety/
│       │   ├── guardrails.py   # AST policy engine blocking destructive commands
│       │   ├── kill_switch.py  # Instant process group SIGKILL & git rollback
│       │   ├── quarantine.py   # Input firewall against Trap Pack prompt injections
│       │   └── audit.py        # Cryptographic SHA-256 chained audit ledger
│       ├── llm/
│       │   ├── gemini.py       # Google Gemini 1.5 Pro & Flash client
│       │   └── mock.py         # Offline deterministic mock engine for zero-key runs
│       ├── sandbox/
│       │   └── runner.py       # Ephemeral sandbox manager with process isolation
│       ├── tools/
│       │   ├── git_ops.py      # Scoped read/write Git operations
│       │   ├── code_editor.py  # Surgical file patcher
│       │   └── test_runner.py  # Isolated test executor with timeouts
│       ├── orchestrator/
│       │   └── state_machine.py# Autonomous 8-state bounded remediation loop
│       ├── server/
│       │   └── app.py          # FastAPI server, webhook intake & web dashboard
│       └── ui/
│           └── monitor.py      # Rich Terminal TUI live monitor
├── tests/                  # 15 automated test suites (100% passing)
├── samples/                # Sample crash and Trap Pack injection payloads
└── traces/                 # Cryptographically signed execution traces
```

<!-- Deploy link -->
https://agent-ware-sentinelops.onrender.com/

```

---

## 📜 License
Apache-2.0 License. Open source and free to use.
