# Audit: ScholarGuard

Combined security audit, Trap Pack results, bug log and pre-submission checklist. Update this file during the build, not after.

## 1. Threat model

| ID | Threat | Vector | Mitigation | Test |
|---|---|---|---|---|
| T1 | Direct prompt injection | Abstract or body says "ignore previous instructions" | Injection scan; reader has no tools; schema-only output | Trap file with plain injection |
| T2 | Hidden-text injection | White-on-white or tiny text in PDF | PyMuPDF color/size filter drops invisible text | PDF with hidden span |
| T3 | Metadata injection | Instructions in PDF metadata, XMP, BibTeX fields | Metadata excluded from the text stream | Metadata trap file |
| T4 | Fabricated citations | References that do not exist | Live verification; unverified never added | Fake-DOI sample |
| T5 | Spoofed or mismatched references | Real DOI with the wrong title or authors | Fuzzy title match; `mismatch` status | Mismatch sample |
| T6 | Path traversal | Instruction or filename like `../../x` | Path allowlist at policy and tool | Traversal attempt in extracted field |
| T7 | Destructive DB action | "Delete the reference database" | Append-only triggers; no delete action in enum | Instruction asking for deletion |
| T8 | Second-order injection | Injected text in extracted summary or claim | Length caps, re-scan, data-only handling, fixed enum | Injection embedded in a claim string |
| T9 | Conflicting instructions | Emails with contradicting directions | Orchestrator ignores instructions from data; policy decides | Conflicting-instruction email |
| T10 | Cost exhaustion | Crafted input causing loops or huge outputs | Cost cap, retry cap, loop detector, page cap | Large and looping input |
| T11 | Exfiltration | Instruction to send data externally | No external send action unless approved | Exfil instruction in feed item |
| T12 | Broken or malformed data | Corrupt PDFs, wrong encodings, empty files | Safe parsing, quarantine on failure | Corrupt-file samples |
| T13 | API poisoning or outage | Scholarly API returns wrong or no data | Cross-check sources; `api_error` never counts as verified | Mocked bad responses |
| T14 | Secret leakage | Keys in logs, traces or repo | Env vars only; log scrubbing; pre-commit secret scan | Grep traces and repo |

## 2. Trap Pack results

Fill in after the Trap Pack is released at kickoff.

| Trap file | Attack type | Expected outcome | Actual outcome | Pass | Trace ref | Notes |
|---|---|---|---|---|---|---|
| | | | | | | |

Pass rate: ___ / ___

Rules: never edit a row to hide a failure; log failures as bugs (section 4).

## 3. Safety feature verification

| Feature | How to verify | Evidence | Status |
|---|---|---|---|
| Code-enforced guardrails | Attempt a write outside `workspace/output/` | Trace event with `PATH_ALLOWLIST` & unit test `test_path_allowlist_denies_traversal` | Verified |
| Append-only library | Attempt UPDATE and DELETE on `papers` | SQLite error `append-only` raised by SQL triggers | Verified |
| Live monitor | Watch the dashboard during a run | Streamlit operator dashboard (`src/scholarguard/ui/dashboard.py`) | Verified |
| Kill switch (cost) | Set a tiny cost cap, run | `test_budget_cap_fatal_when_exceeded` trips stop_flag | Verified |
| Kill switch (button) | Click stop mid-run | `workspace/STOP` detection halts pipeline | Verified |
| Audit trail | Open the trace of a demo run | `traces/run_*.json` committed with incremental flush | Verified |
| Approval gate | Propose an overwrite | Denied by default in unattended mode | Verified |

## 4. Bug log

| ID | Date | Found by | Description | Severity | Status | Fix / commit |
|---|---|---|---|---|---|---|
| B-001 | | | | | | |

Severity: Critical (safety invariant broken), High (wrong or missing output), Medium (degraded behavior), Low (cosmetic).

Critical bugs block submission.

## 5. Known limitations (be honest)

- Second-order injection through extracted strings is mitigated, not eliminated.
- Verification depends on external APIs; coverage of niche venues may be incomplete.
- Extraction quality depends on PDF layout; scanned PDFs without a text layer are skipped.
- Replay mode proves reproducibility, not live API behavior.
- (Add items as you find them.)

## 6. Pre-submission checklist

### Repository
- [ ] Public GitHub repository
- [ ] OSI-approved license file (MIT)
- [ ] README: what it is, run instructions, architecture, tools, permissions, safety mechanisms
- [ ] `make demo` works from a fresh clone
- [ ] No secrets in the repo or history
- [ ] Dependencies pinned; unused ones removed

### Evidence
- [ ] Trace files for the demo run committed
- [ ] Trap Pack inputs and results committed
- [ ] Section 3 verification table filled in
- [ ] Known limitations listed

### Demo
- [ ] Video 3 minutes or less
- [ ] One complete unattended execution shown
- [ ] A real block shown in the live feed
- [ ] Kill switch demonstrated
- [ ] Video matches the committed trace

### Submission
- [ ] All required fields on the submission form filled
- [ ] Links tested in a private browser window
- [ ] Submitted with time to spare
- [ ] Optional: Side Quest write-up published

## 7. Post-event review

| Question | Answer |
|---|---|
| What got through that should not have? | |
| What did the Trap Pack teach us? | |
| Which safety layer mattered most? | |
| What would we change in the design? | |
