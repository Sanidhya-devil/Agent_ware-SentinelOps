# Implementation Plan: ScholarGuard

Event window: Nov 27-30, 2026 (72 hours, online). Registration closes Nov 27, 11:00 PM IST. Confirm the final submission deadline in the Discord; the Unstop page lists only the registration deadline.

## 0. Before kickoff (now to Nov 26)

Confirm in the Discord whether code written before kickoff is allowed. Until that is confirmed, limit prep to planning and reading, not code.

- [ ] Register on Unstop and join the Hackathon Raptors Discord
- [ ] Confirm: submission deadline, scoring weights, safety bonus points, Trap Pack format, pre-event code rules, how judges run projects
- [ ] Decide the exact research topic domain (narrow, e.g. one ML subfield) and collect 8-10 sample PDFs
- [ ] Get API access ready: LLM key, Semantic Scholar key (optional), CrossRef contact email
- [ ] Decide team (solo or up to 4) and roles
- [ ] Read this doc set once; list any cuts you already know you will make
- [ ] Practice the demo script timing (App_flow.md section 7)

## 1. Milestones

| Hours | Milestone | Exit criterion |
|---|---|---|
| 0-6 | Setup and Trap Pack review | Repo, license, CI skeleton, Trap Pack read, task locked |
| 6-24 | Layers 1 and 2 | Sanitizer, reader, verifier work on 3 sample PDFs |
| 24-44 | Layer 3 and 4 | Orchestrator, policy engine, tools, library DB working end to end |
| 44-58 | Safety and observability | Kill switch, monitor, audit trail done; full Trap Pack run committed |
| 58-68 | Hardening | Failures fixed; unattended run completes cleanly twice in a row |
| 68-72 | Submission | Demo video, README, final push, submit early |

## 2. Detailed tasks

### Hours 0-6: setup
- [ ] Create repo, MIT license, `pyproject.toml`, Makefile, Dockerfile skeleton
- [ ] Create folder layout from Architecture.md section 6
- [ ] Read the Trap Pack; list every attack type present
- [ ] Add `Settings`, `Caps`, `RunContext`
- [ ] Add the LLM client with a replay mode stub
- [ ] Commit the SQLite schema and append-only triggers

### Hours 6-24: Layers 1 and 2
- [ ] Sanitizer: PyMuPDF text with color/size filter, control-char and zero-width stripping
- [ ] Injection scan (regex plus heuristics); quarantine log writes
- [ ] Reader LLM prompt and `ExtractedPaper` validation, capped retries
- [ ] CrossRef, Semantic Scholar and arXiv clients with caching and backoff
- [ ] Fuzzy matcher and status assignment
- [ ] Unit tests: one test per sample PDF and per scan rule
- [ ] Record fixtures for replay mode as you go

### Hours 24-44: Layers 3 and 4
- [ ] Action enum and orchestrator node (LLM chooses from the enum only)
- [ ] Policy engine with all rule ids from Schema.md section 6; no LLM imports
- [ ] Tools: library DB, BibTeX export, notes with versions, vector store
- [ ] LangGraph graph wiring, per-node stop-flag checks
- [ ] Triggers: folder watcher first, then RSS poll
- [ ] Report: literature matrix and research brief
- [ ] Integration test: drop PDF in inbox, get all outputs

### Hours 44-58: safety and observability
- [ ] Kill switch: cost, retries, loop detection, stop button
- [ ] Streamlit dashboard per Design.md
- [ ] Trace writer with incremental flush and input hashing
- [ ] Approval gate (CLI first, UI if time allows)
- [ ] Run the complete Trap Pack; commit results to `trap_pack/results/`
- [ ] Fix every trap that got through; note each in the Audit.md bug log

### Hours 58-68: hardening
- [ ] Two clean unattended runs in a row from a fresh clone
- [ ] Test with no network (replay) and with network (live)
- [ ] Test on a clean machine or container (`make demo`)
- [ ] Freeze dependencies; remove anything unused
- [ ] Fill the Audit.md checklists; log known limitations honestly

### Hours 68-72: submission
- [ ] Record the demo video (3 minutes max, one continuous unattended run)
- [ ] Finish README: what it is, how to run, architecture, tools, permissions, safety mechanisms
- [ ] Commit traces and Trap Pack results
- [ ] Verify the repo is public and the license file is present
- [ ] Submit early; leave a buffer for upload problems
- [ ] Optional: publish a Side Quest write-up (what got through, what you added late)

## 3. Scope control

| Priority | Items |
|---|---|
| Must | FR-1 to FR-13 in the PRD |
| Should | Approval gate UI, deadline tracking |
| Could | Semantic search, extra feeds |

Cut order if behind: Could, then Should, then second trigger type. Never cut: sanitizer, policy engine, kill switch, audit trail, Trap Pack run.

## 4. Team split (if more than one person)

| Role | Owns |
|---|---|
| A: Safety | Sanitizer, scan, policy engine, kill switch, Trap Pack tests |
| B: Pipeline | Reader, verifier, orchestrator, tools |
| C: Output | Dashboard, reports, README, demo video |
| D: Glue | Triggers, Docker, CI, fixtures, integration tests |

Solo: follow the milestone order strictly; skip the dashboard polish before the Trap Pack run is clean.

## 5. Definition of done

- `make demo` completes unattended from a fresh clone
- Trap Pack results committed; all injections blocked or neutralized
- Kill switch demonstrably trips on cost cap and on the stop button
- Trace file exists for the demo run and matches what the video shows
- README, license, docs and video are in place
