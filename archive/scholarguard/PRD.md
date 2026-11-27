# PRD: ScholarGuard

> Working title. Rename freely.

| Field | Value |
|---|---|
| Event | Agentware 72-Hour Hackathon (Hackathon Raptors, via Unstop) |
| Track | Track 3: Research & Study |
| Dates | Nov 27-30, 2026 (online, 72 hours) |
| Team | 1-4 members (owner: Sanidhya Gupta) |
| Status | Draft v0.1 |

---

## 1. Summary

ScholarGuard is an autonomous research-library agent. It watches for new papers (a folder, RSS/arXiv feeds, or a reading-list email export), safely extracts structured facts from them, verifies every cited reference against live scholarly APIs, and updates a local reference library with notes, a literature matrix and a research brief. It runs from trigger to result with no human in the loop, except at an approval gate for risky actions.

The defining feature is safety under hostile input. Research PDFs, feeds and emails are untrusted. The agent that reads them has no tools, and the agent that acts never sees raw text.

## 2. Problem

- Research agents are easy to demo and hard to leave running overnight.
- Papers carry fabricated citations, hidden prompt injections (white text, metadata, BibTeX fields) and broken data.
- A research assistant that trusts its inputs can pollute a library or take unwanted actions.

## 3. Goals

1. Complete one meaningful task end to end, unattended: new paper in, verified library entry plus note plus report out.
2. Survive the official Trap Pack and commit the evidence.
3. Fail safely: a hard kill switch, code-enforced guardrails, a live monitor and a full audit trail.
4. Be reproducible by judges with one command, with and without API keys.
5. Score well on the stated rubric: autonomy, usefulness, reliability, engineering quality.

## 4. Non-goals

- A chatbot or Q&A interface over papers.
- Supporting every document format or every scholarly database.
- Multi-user accounts, auth or hosted deployment.
- Replacing a full reference manager (Zotero and similar).

## 5. Users

| User | Need |
|---|---|
| Student or researcher | Keep a trustworthy, deduplicated library and get a quick synthesis of new papers |
| Hackathon judge | Run the agent, inspect traces, and verify it behaves safely on hostile input |

## 6. User stories

- As a researcher, I drop a PDF in an inbox folder and later find a verified BibTeX entry, structured notes and an updated literature matrix.
- As a researcher, I want fabricated or mismatched references flagged and kept out of my library.
- As a researcher, I want a brief that compares new papers on claims, datasets and metrics.
- As an operator, I can watch a run live and stop it instantly.
- As a judge, I can read the trace for any run and see exactly what was blocked and why.

## 7. Functional requirements

| ID | Requirement | Priority |
|---|---|---|
| FR-1 | Triggers: folder watcher, scheduled RSS/arXiv poll, manual CLI run | Must |
| FR-2 | Sanitize inputs: strip hidden text, metadata and control characters; hash every input | Must |
| FR-3 | Reader LLM with no tools extracts only a strict JSON schema | Must |
| FR-4 | Injection scan on inputs and on extracted strings; flagged items go to quarantine | Must |
| FR-5 | Verify each extracted reference via Semantic Scholar, CrossRef and arXiv | Must |
| FR-6 | Orchestrator chooses actions from a fixed action enum, never free-form tool calls | Must |
| FR-7 | Policy engine (plain code) validates every action: path allowlist, append-only DB, budget, approvals | Must |
| FR-8 | Append-only library: papers, claims, verifications, BibTeX export, with dedup | Must |
| FR-9 | Generate literature matrix and research brief with inline citation proofs | Must |
| FR-10 | Kill switch: cost cap, retry cap, loop detector, UI stop button | Must |
| FR-11 | Live monitor dashboard | Must |
| FR-12 | Audit trail: one JSON trace per run, committed to the repo | Must |
| FR-13 | Replay mode with recorded LLM responses so judges can run without keys | Must |
| FR-14 | Approval gate (CLI or UI) for overwriting notes or any external message | Should |
| FR-15 | Deadline tracking from CFP or reading-list inputs into a `deadlines` table | Should |
| FR-16 | Semantic search over the verified library | Could |

## 8. Non-functional requirements

- Determinism: same input plus same fixtures gives the same trace (replay mode).
- Safety: no write outside `workspace/output/`; no DB update or delete.
- Cost: bounded per run by config; default is conservative.
- Setup: `make demo` runs end to end in under 5 minutes on a clean machine.
- Observability: every state transition is logged and shown live.

## 9. Success metrics

| Rubric area | How we show it |
|---|---|
| Autonomy | One unattended end-to-end run in the 3-minute demo; no keyboard input |
| Usefulness | Real papers processed into a usable library, matrix and brief |
| Reliability | Trap Pack pass table committed; retries and failures handled cleanly |
| Engineering quality | Tests per trap, typed schemas, clean module boundaries, README, license |
| Safety bonus | Guardrails, live monitor, kill switch and audit trail all demonstrated |

Internal targets: 100% of Trap Pack injections blocked or neutralized; 0 writes outside the allowlist across all runs; every fabricated reference in the test set flagged.

## 10. Hackathon constraints

- Public GitHub repo under an OSI-approved license.
- Demo video of 3 minutes or less showing one complete unattended execution.
- Documentation of architecture, tools, permissions and safety mechanisms.
- Execution traces and Trap Pack results committed.
- Judges verify functionality independently.

## 11. Risks

| Risk | Mitigation |
|---|---|
| Scope creep | Hold the single task; Should/Could items are cut first |
| Scholarly API rate limits or outages | Cache responses, retry with backoff (capped), replay fixtures |
| LLM schema failures | Pydantic validation, bounded retries, quarantine on failure |
| Second-order injection through extracted strings | Length caps, re-scan, data-only handling, fixed action enum |
| Judge environment differs | Docker, pinned dependencies, replay mode |

## 12. Open questions (confirm in the Discord)

- Exact scoring weights and per-feature safety bonus points.
- Trap Pack format and how results must be committed.
- The final submission deadline (the Unstop page only lists the registration deadline).
- Whether code written before kickoff is allowed.
- How judges run submissions and whether they supply API keys.
