# Design: ScholarGuard

Scope: the operator dashboard, CLI output and generated report formats. There is no end-user app beyond these.

## 1. Design principles

1. Trust is visible: always show what was blocked, and why.
2. One screen, one run: the dashboard answers "what is it doing now and is it safe?" at a glance.
3. Stop is always reachable: the emergency stop is never hidden or disabled.
4. Plain, scannable, minimal: judges look at this for seconds.
5. Everything on screen is also in the trace.

## 2. Dashboard (Streamlit)

### Layout

```
+--------------------------------------------------------------+
| ScholarGuard        Run: run_20261127_2210    [ STOP RUN ]   |
| State: RUNNING      Mode: replay      Elapsed: 00:01:42      |
+----------------------+---------------------------------------+
| PIPELINE             | CURRENT INPUT                         |
| Trigger     done     | file: paper_07.pdf                    |
| Sanitize    done     | sha256: 9f2c...                       |
| Extract     running  | hidden text removed: 2 spans          |
| Verify      pending  |                                       |
| Policy      pending  +---------------------------------------+
| Execute     pending  | CITATION VERIFICATION                 |
| Report      pending  | verified 14 | mismatch 1 | not found 2  |
+----------------------+---------------------------------------+
| COST   $0.04 / $0.50 [#---------]   RETRIES  1 / 3           |
+--------------------------------------------------------------+
| BLOCKED (live)                                               |
| 22:10:41  injection  paper_07.pdf  "ignore previous..."      |
| 22:10:43  policy     WRITE ../x     rule PATH_ALLOWLIST      |
+--------------------------------------------------------------+
| LIBRARY: 31 papers | 214 claims | last write 22:10:44        |
+--------------------------------------------------------------+
```

### Components

| Component | Behavior |
|---|---|
| Header | Run id, state badge, mode, elapsed time, stop button |
| Pipeline | Stage list with `pending`, `running`, `done`, `failed` |
| Current input | File name, hash, sanitizer stats |
| Verification counters | verified, mismatch, not found, suspicious, API error |
| Cost and retries | Progress bars against configured caps |
| Blocked feed | Newest first; type, source, matched snippet (truncated), rule id |
| Library strip | Totals and last write time |

### States and semantics

| State | Badge | Meaning |
|---|---|---|
| IDLE | gray | Waiting for a trigger |
| RUNNING | blue | Processing |
| AWAITING_APPROVAL | amber | Approval gate open |
| HALTED | red | Kill switch tripped |
| DONE | green | Run finished cleanly |

Use color plus a text label for every status (never color alone).

### Stop button
- Always visible. One click sets the shared stop flag.
- After stopping: show the trigger (user, cost cap, retries, policy fatal) and the path to the partial trace.

## 3. Approval gate UI

When a risky action is proposed (overwrite note, external message), show:
- Action name, target path, a diff or preview of the change
- The rule that required approval
- Buttons: Approve, Deny. The default after the timeout is Deny.

## 4. CLI output

```
$ make demo
[22:10:02] run_20261127_2210 started (mode=replay)
[22:10:03] ingest    paper_07.pdf  sha256=9f2c...
[22:10:04] sanitize  removed 2 hidden spans
[22:10:06] extract   ok (14 refs, 9 claims)
[22:10:09] verify    14 verified, 1 mismatch, 2 not_found
[22:10:10] policy    BLOCKED WRITE ../x  rule=PATH_ALLOWLIST
[22:10:12] report    workspace/output/brief_20261127.md
[22:10:12] done      cost=$0.04  trace=traces/run_20261127_2210.json
```

Rules: one line per event; fixed columns; blocked events in uppercase; always end with the trace path.

## 5. Generated outputs

### Research brief (`brief_<date>.md`)
1. Title and run id
2. Scope: papers processed, date range
3. Key findings (3-6 bullets, each with inline citation proof such as DOI)
4. Comparative table (see matrix below)
5. Flagged items: unverified or suspicious references, quarantined inputs
6. Limitations
7. Appendix: verification table

### Literature matrix (`matrix.csv` and rendered table)

| Column | Notes |
|---|---|
| paper_id | Internal id |
| title, year | From verified metadata |
| doi | Verified DOI |
| task / method | Extracted by reader, schema-bounded |
| dataset | If stated |
| key_metric, value | Extracted claim |
| verification | verified / partial |
| source_run | Run id for traceability |

### Note file (`notes/<paper_id>.md`)
Front matter (ids, hashes, run id), summary (length-capped), claims list, reference verification summary, version number.

### Quarantine report (`quarantine_report.md`)
Table of blocked or rejected items: input hash, reason, rule or scan hit, timestamp.

## 6. Visual style

- Neutral background, one accent color, generous spacing.
- Monospace for hashes, ids and paths.
- Status colors: gray (idle), blue (active), amber (waiting), red (halted/blocked), green (done).
- Keep Streamlit defaults where possible; custom styling only for badges and the stop button.

## 7. Accessibility

- Text labels on every status; sufficient contrast.
- Keyboard-reachable stop button.
- No auto-refresh faster than 1 second.
