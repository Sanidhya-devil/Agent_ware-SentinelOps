# Future Plan: ScholarGuard

Everything here is out of scope for the 72-hour build. Revisit after submission.

## 1. Short term (first 2 weeks after the event)

| Item | Why |
|---|---|
| Fix every issue logged in Audit.md | Turn hackathon shortcuts into proper code |
| Write a public blog post on the quarantine design | Portfolio value and feedback |
| Publish the Side Quest style write-up if not done | Explains what failed and what was added |
| Add a proper CI pipeline (tests, lint, type check) | Engineering quality |
| Clean README, add a short architecture video | Easier for others to understand and reuse |

## 2. Medium term (1-3 months)

### Product features
- Merge in Blueprint C: a deadline, CFP and literature radar, with reading schedules by urgency.
- Merge in Blueprint B: a paper-to-code claim auditor that checks claimed hyperparameters and splits against the official repo.
- Zotero and BibTeX import/export, so the library syncs with tools people already use.
- Better extraction: tables, figures and equations; multi-column layout handling.
- Support more sources: OpenReview, PubMed, ACL Anthology, institutional repositories.
- Semantic search and question answering over the verified library, with citation proofs.

### Safety and reliability
- A larger adversarial test suite (more injection styles, multilingual, Unicode tricks, malicious PDFs).
- A second, independent injection classifier and a comparison of detection rates.
- Run the reader in a stronger sandbox (separate process or container, no network except the model API).
- A proper evaluation harness with metrics: extraction accuracy, verification precision and recall, block rate.
- Local open-weight reader model option to remove the API dependency.

### Engineering
- Move from SQLite to Postgres if multi-user use appears.
- Replace the Streamlit dashboard with a FastAPI and WebSocket service plus a small frontend.
- Structured logging to OpenTelemetry; cost tracking per paper.
- Packaging as an installable CLI (`pipx install scholarguard`).

## 3. Long term (3-12 months)

- Multi-user, hosted version with accounts and per-user libraries.
- Team and lab workspaces with shared libraries and permissions.
- Scheduled monitoring digests (email or chat) with an approval gate for outbound messages.
- A plugin system for new sources and new verifiers.
- A generic "safe agent runtime" extracted from this project: quarantine reader, policy engine, kill switch and audit trail reusable for other agents (finance, support, DevOps).

## 4. Career and business angles

- Use the repo as a portfolio project for ML/AI internship applications: link the repo, trace examples and the write-up.
- Package the safe-agent runtime as a reusable library or a service offered to freelance clients who need guarded agents.
- Offer research-library automation to labs or students as a small paid pilot.
- Turn the write-up into a talk or workshop for a college tech club.

## 5. Risks and open questions

- API terms and rate limits for scholarly services may restrict commercial use; check before offering a paid service.
- PDFs may be copyrighted; store extracted metadata and short summaries, not full text.
- Model costs may grow with scale; budget caps need per-user limits.
- Safety claims must stay honest: the design reduces injection risk but does not eliminate second-order risk. Keep measuring.

## 6. Decision log (fill in after the event)

| Date | Decision | Reason |
|---|---|---|
| | | |
