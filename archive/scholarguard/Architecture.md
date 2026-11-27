# Architecture (TRD): ScholarGuard

## 1. Design principle

Separate the reader from the actor. The component that reads hostile text has zero tools. The component with tools never receives raw text. Everything crossing the boundary is schema-validated JSON, and every action passes a deterministic policy engine that contains no LLM.

## 2. System overview

```
Untrusted inputs (PDFs, feeds, emails, Trap Pack)
        |
        v
[L1 Quarantine parser]  zero tools, strict JSON schema
        |  validated JSON only
        v
[L2 Citation verifier]  Semantic Scholar, CrossRef, arXiv
        |
        v
[L3 Orchestrator + Policy engine]  fixed action enum, code-enforced rules
        |                         \
   approved                        violation / loop / cost spike
        v                                   v
[L4 Scoped tools]                    [Kill switch + quarantine log]
        |
        v
Library DB, vector store, BibTeX, notes, report

Cross-cutting: live monitor, audit trail (every layer)
```

## 3. Layers

### L1 Quarantine parser
- Sanitizer (deterministic): PyMuPDF extracts text with font color, size and position. Drops invisible text (white on white, near-zero font size, off-page), strips control characters and zero-width Unicode, removes metadata fields from the text stream.
- Injection scan: regex and heuristics, plus an optional classifier. Hits are logged to `quarantine_log` with the input hash.
- Reader LLM: no tools, no memory, fixed system prompt. Output must parse into `ExtractedPaper` (see Schema.md). Parse failure leads to a capped retry, then quarantine.
- Output: validated JSON only.

### L2 Citation verifier
- Deterministic code with HTTP clients. For each reference: DOI lookup in CrossRef; title and author search in Semantic Scholar; arXiv ID lookup.
- Fuzzy title match (`rapidfuzz`) with a threshold. Status: `verified`, `mismatch`, `not_found`, `suspicious`, `api_error`.
- Only `verified` references are eligible for the library. Others go to the quarantine report.

### L3 Orchestrator and policy engine
- LangGraph state machine. The orchestrator LLM only chooses from a fixed `Action` enum: `ADD_PAPER`, `ADD_CLAIMS`, `WRITE_NOTE`, `UPDATE_MATRIX`, `ADD_DEADLINE`, `BUILD_BRIEF`, `SKIP`, `ESCALATE`.
- Policy engine is plain Python, called before every action. Rules: path allowlist, append-only DB, approval gate for overwrites and external messages, budget cap, retry cap, loop detector.
- Decision output is `PolicyDecision(allowed, rule_id, reason)`, logged to the trace.

### L4 Scoped tools
- `library_db` (SQLite, append-only triggers), `vector_store` (ChromaDB), `bibtex` (export), `notes` (versioned), `report` (Jinja2), `deadlines`.
- Each tool accepts typed arguments and re-validates paths and sizes itself (defense in depth).

### Cross-cutting
- Kill switch: shared `RunContext.stop_flag` checked at every node. Triggers: cost cap, retry cap, loop detector, UI stop button, policy "fatal" decision.
- Live monitor: Streamlit dashboard reading run state and events.
- Audit trail: JSON trace per run, SHA-256 of every input, every state transition.

## 4. Trust boundaries

| Boundary | Rule |
|---|---|
| Inputs to L1 | All content untrusted; hashed on entry |
| L1 to L2 | Validated JSON only; no raw text |
| L2 to L3 | Only verified records plus a reasons list for the rest |
| L3 to L4 | Only policy-approved, schema-validated actions |
| L4 to filesystem | Only `workspace/output/`, DB, vector store |

### Residual risk: second-order injection
Extracted strings (summaries, claim text) can still carry injected text. Mitigations: length caps; second injection scan on extracted fields; strings are passed to LLMs only as delimited data; the orchestrator cannot call tools directly; actions come from a fixed enum; arguments are validated by code. This risk is documented in Audit.md.

## 5. Tech stack

| Area | Choice |
|---|---|
| Language | Python 3.11 |
| Orchestration | LangGraph |
| Validation | Pydantic v2 |
| LLMs | Reader: small fast model. Orchestrator/synthesis: stronger model. Both configurable; replay mode needs neither |
| PDF | PyMuPDF |
| Scholarly APIs | Semantic Scholar Graph API, CrossRef REST, arXiv API |
| HTTP | httpx, tenacity (capped retries) |
| Matching | rapidfuzz |
| Embeddings | sentence-transformers (local small model) |
| Vector store | ChromaDB (local) |
| Relational | SQLite, bibtexparser |
| Triggers | watchdog, feedparser, APScheduler |
| UI | Streamlit |
| Reports | Jinja2, pandas |
| Tests | pytest |
| Packaging | uv or Poetry, Docker, Makefile |
| License | MIT |

## 6. Module layout

```
scholarguard/
  src/scholarguard/
    config.py            settings, caps, model names
    context.py           RunContext: budget, retries, stop flag
    llm/                 client.py, mock.py (replay fixtures)
    triggers/            folder_watch.py, rss_poll.py, scheduler.py
    quarantine/          sanitizer.py, injection_scan.py, extractor.py
    verify/              crossref.py, semantic_scholar.py, arxiv.py, matcher.py
    orchestrator/        graph.py, nodes.py, actions.py
    policy/              engine.py, rules.py, approvals.py, killswitch.py
    tools/               library_db.py, vector_store.py, bibtex.py,
                         notes.py, report.py, deadlines.py
    audit/               trace.py, hashing.py
    ui/                  dashboard.py
  workspace/             inbox/  output/  quarantine/
  traces/                run_<timestamp>.json
  trap_pack/             inputs/  results/
  fixtures/              recorded LLM and API responses
  tests/
  docs/
  Makefile  pyproject.toml  Dockerfile  LICENSE  README.md
```

## 7. LangGraph flow

```
trigger -> ingest -> sanitize -> extract -> validate -> verify
       -> decide -> policy_gate -> execute -> synthesize -> report -> finalize
```

Every node: check `stop_flag`, log enter/exit, add cost, append to the trace. `policy_gate` can route to `escalate` (approval) or `halt` (kill switch).

## 8. Failure handling

| Failure | Behavior |
|---|---|
| Reader output fails schema | Retry up to N, then quarantine the input |
| Scholarly API timeout or 429 | Backoff, retry up to N, then mark `api_error` (never mark verified) |
| Policy denial | Skip action, log rule and reason, continue |
| Cost cap or loop detected | Kill switch halts, trace committed, partial results kept |
| Crash | Trace flushed incrementally so a partial trace always exists |

## 9. Run modes

- `live`: real LLM and API calls.
- `replay`: recorded fixtures, no keys needed; used for judge reproducibility and tests.
- `demo`: replay with a prepared inbox plus the dashboard.

## 10. Security notes

- Secrets only via environment variables; never committed.
- Network egress limited to the three scholarly APIs and the configured LLM endpoint.
- The policy engine and kill switch import no LLM client code.
