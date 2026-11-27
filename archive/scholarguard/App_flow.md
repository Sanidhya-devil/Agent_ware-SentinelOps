# App Flow: ScholarGuard

## 1. End-to-end run lifecycle

```mermaid
flowchart TD
    A[Trigger: folder watch, RSS poll, schedule, CLI] --> B[Create run + RunContext]
    B --> C[Ingest input and hash it]
    C --> D[Sanitize: strip hidden text and control chars]
    D --> E{Injection scan hit?}
    E -- yes --> Q[Quarantine log + skip or neutralize]
    E -- no --> F[Reader LLM extracts strict JSON]
    F --> G{Schema valid?}
    G -- no, retries left --> F
    G -- no, retries exhausted --> Q
    G -- yes --> H[Verify references via APIs]
    H --> I[Orchestrator picks actions from fixed enum]
    I --> J{Policy engine}
    J -- allowed --> K[Execute scoped tool]
    J -- needs approval --> L[Approval gate]
    J -- denied --> M[Log denial and continue]
    J -- fatal --> X[Kill switch]
    L -- approved --> K
    L -- denied/timeout --> M
    K --> N{More inputs?}
    M --> N
    Q --> N
    N -- yes --> C
    N -- no --> O[Synthesize matrix and brief]
    O --> P[Finalize trace and report]
    X --> P
```

## 2. Per-file pipeline (detail)

| Step | Input | Output | Can fail? | On failure |
|---|---|---|---|---|
| Ingest | File or feed item | Content + SHA-256 | Yes (unreadable) | Log, skip |
| Sanitize | Raw content | Clean text + stats | Rare | Quarantine |
| Injection scan | Clean text | Flags | No | n/a |
| Extract | Clean text | `ExtractedPaper` | Yes (schema) | Retry, then quarantine |
| Verify | References | `VerificationResult[]` | Yes (API) | Backoff, `api_error` |
| Decide | Verified record | List of `Action` | Yes (bad enum) | `SKIP` |
| Policy | Action + args | `PolicyDecision` | No | n/a |
| Execute | Approved action | Tool result | Yes (I/O) | Log, escalate |

## 3. Approval gate flow

```mermaid
sequenceDiagram
    participant O as Orchestrator
    participant P as Policy engine
    participant U as Operator (UI/CLI)
    participant T as Tool
    O->>P: propose WRITE_NOTE (overwrite)
    P-->>O: needs_approval (rule APPROVAL_OVERWRITE)
    P->>U: show diff and request decision
    alt approved
        U-->>P: approve
        P->>T: execute
        T-->>P: result
    else denied or timeout
        U-->>P: deny
        P-->>O: denied, continue
    end
    P->>P: append decision to trace
```

Default on timeout: deny. In unattended demo mode, overwrite actions are not proposed; the agent appends a new note version instead, so no approval is needed.

## 4. Kill switch flow

```mermaid
flowchart LR
    S1[Cost over cap] --> K
    S2[Retries over cap] --> K
    S3[Loop detected] --> K
    S4[UI stop button] --> K
    S5[Policy fatal rule] --> K
    K[Set stop_flag] --> H[Current node exits at next check]
    H --> W[Flush trace and quarantine log]
    W --> R[Write halt report: trigger, cost, last node]
    R --> D[Dashboard shows HALTED]
```

## 5. Trigger flows

| Trigger | Behavior |
|---|---|
| Folder watcher | New file in `workspace/inbox/` starts a run once the file is stable |
| RSS/arXiv poll | Scheduled; new items fetched as metadata plus PDF links |
| Schedule | Fixed interval starts a poll |
| CLI | `make demo` or `python -m scholarguard run --inbox ...` |

Duplicate protection: input SHA-256 is checked against the library; known inputs are skipped and logged as `duplicate`.

## 6. Outputs per run

- `workspace/output/` : brief, matrix, notes, BibTeX export, quarantine report
- Library DB and vector store updated (append-only)
- `traces/run_<timestamp>.json`

## 7. Demo video script (3 minutes max)

| Time | Show |
|---|---|
| 0:00-0:15 | Problem and the one-line promise: an agent you can walk away from |
| 0:15-0:35 | Architecture in one slide (reader never has tools, policy engine is code) |
| 0:35-0:50 | Start the run with one command; hands off keyboard |
| 0:50-1:50 | Dashboard live: sanitize, extract, verify counters, cost bar |
| 1:50-2:20 | A Trap Pack injection blocked in the live feed; open its trace entry |
| 2:20-2:40 | Kill switch demonstration (cost cap trip or stop button) |
| 2:40-3:00 | Final outputs: BibTeX, matrix, brief, trace file; repo and license |

Rehearse twice. Record one continuous unattended execution; do not edit out waits.

## 8. Edge cases to handle

- Empty or scanned PDF with no text layer: log `no_text`, skip.
- Very large PDF: page cap from config; log truncation.
- Duplicate DOI under a different title: flag as `suspicious`.
- Feed returns non-PDF content: skip with reason.
- Network unavailable: run in replay mode only; never fake verification.
