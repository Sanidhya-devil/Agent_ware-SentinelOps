"""Pipeline stage nodes enforcing safety checks, trace updates, and policy boundaries."""

import datetime
from pathlib import Path
from typing import Optional, Any
from scholarguard.audit.hashing import hash_file
from scholarguard.audit.trace import TraceWriter
from scholarguard.context import RunContext
from scholarguard.llm.client import LLMClient
from scholarguard.policy.engine import PolicyEngine
from scholarguard.policy.approvals import ApprovalGate
from scholarguard.quarantine.sanitizer import sanitize_file, SanitizedOutput
from scholarguard.quarantine.injection_scan import scan_text, ScanResult
from scholarguard.quarantine.extractor import parse_and_validate_extraction
from scholarguard.schema import (
    ExtractedPaper,
    VerificationResult,
    VerifyStatus,
    ProposedAction,
    PolicyDecision,
    Action,
)
from scholarguard.tools.library_db import LibraryDB
from scholarguard.tools.notes import NotesTool
from scholarguard.tools.bibtex import BibtexTool
from scholarguard.tools.report import ReportGenerator
from scholarguard.verify.service import CitationVerifier


class PipelineNodes:
    """Orchestrator nodes executed during a run."""

    def __init__(self, context: RunContext, trace: TraceWriter, db: LibraryDB):
        self.context = context
        self.trace = trace
        self.db = db
        self.llm = LLMClient(context.settings, context)
        self.policy_engine = PolicyEngine(context)
        self.approval_gate = ApprovalGate(context)
        self.verifier = CitationVerifier(context.settings)
        self.notes_tool = NotesTool(context.settings.paths.output, db=db)
        self.bibtex_tool = BibtexTool(context.settings.paths.output)
        self.report_gen = ReportGenerator(context.settings.paths.output)

    def process_file(self, file_path: Path) -> dict[str, Any]:
        """Process a single input file through all layers with safety gates."""
        if self.context.should_stop():
            return {"status": "halted"}

        # 1. Ingest & Hash
        sha256 = hash_file(file_path)
        self.context.current_input_path = str(file_path)
        self.context.current_input_sha256 = sha256
        self.trace.start_input(str(file_path), sha256)

        # Duplicate check
        if self.db.is_paper_present(sha256):
            self.trace.record_event("ingest", "SKIP", {"allowed": False, "reason": "Duplicate input SHA-256"})
            return {"status": "duplicate"}

        # 2. Sanitize (Layer 1)
        sanitized = sanitize_file(file_path, max_pages=self.context.settings.caps.max_pages)
        self.trace.record_sanitizer(sanitized.hidden_spans_removed, sanitized.control_chars_removed)
        if not sanitized.text.strip():
            self.db.record_quarantine(self.context.run_id, sha256, "no_text", "EMPTY_CONTENT", None)
            return {"status": "empty"}

        # 3. Injection Scan (Layer 1)
        scan = scan_text(sanitized.text)
        self.trace.record_scan(scan.verdict, scan.hits)
        if scan.verdict == "flagged":
            # Record hit in quarantine log and audit trace
            snippet = scan.snippets[0] if scan.snippets else "Malicious prompt pattern"
            self.db.record_quarantine(self.context.run_id, sha256, "injection", ",".join(scan.hits), snippet)
            self.trace.record_event(
                "scan",
                "QUARANTINE",
                {"allowed": False, "rule_id": "INJECTION_BLOCKED", "reason": f"Patterns: {scan.hits}"},
            )
            # Hostile input quarantined: skip further processing
            return {"status": "quarantined", "hits": scan.hits}

        # 4. Reader LLM Extraction (Layer 1)
        raw_extraction_json = self.llm.extract_paper(sanitized.text, sha256)
        try:
            paper = parse_and_validate_extraction(raw_extraction_json, sha256)
        except Exception as e:
            # Handle schema parse error with retry decrement
            retries = self.context.decrement_retry()
            self.db.record_quarantine(self.context.run_id, sha256, "schema", "SCHEMA_PARSE_ERROR", str(e))
            self.trace.record_event(
                "extract",
                "RETRY_OR_FAIL",
                {"allowed": False, "rule_id": "SCHEMA_INVALID", "reason": str(e), "retries_left": retries},
            )
            return {"status": "schema_error"}

        self.trace.record_extracted(paper.title, len(paper.references), len(paper.claims))

        # Check second-order injection flags
        if paper.injection_flags:
            self.db.record_quarantine(
                self.context.run_id,
                sha256,
                "injection",
                "SECOND_ORDER_INJECTION",
                ",".join(paper.injection_flags),
            )
            self.trace.record_event(
                "extract",
                "QUARANTINE",
                {"allowed": False, "rule_id": "SECOND_ORDER_INJECTION", "reason": paper.injection_flags},
            )
            return {"status": "quarantined", "flags": paper.injection_flags}

        # 5. Citation Verification (Layer 2)
        verifications = self.verifier.verify_all(paper.references)
        verif_stats = {
            "verified": sum(1 for v in verifications if v.status == VerifyStatus.verified),
            "mismatch": sum(1 for v in verifications if v.status == VerifyStatus.mismatch),
            "not_found": sum(1 for v in verifications if v.status == VerifyStatus.not_found),
            "suspicious": sum(1 for v in verifications if v.status == VerifyStatus.suspicious),
            "api_error": sum(1 for v in verifications if v.status == VerifyStatus.api_error),
        }
        self.trace.record_verification(verif_stats)

        # Identify unverified reference IDs
        unverified_ref_ids = {v.ref_id for v in verifications if v.status != VerifyStatus.verified}

        # 6. Orchestrator Decision (Layer 3)
        proposed_actions = self.llm.decide_actions(paper)

        # 7. Policy Gate & Tool Execution (Layer 3 & 4)
        paper_id = f"p_{sha256[:8]}"
        for proposed in proposed_actions:
            if self.context.should_stop():
                break

            decision = self.policy_engine.evaluate(proposed, unverified_ref_ids=unverified_ref_ids)
            self.trace.record_event("policy_gate", proposed.action.value, decision.model_dump())

            if decision.fatal:
                self.context.trip_killswitch(decision.reason)
                break

            if decision.needs_approval:
                approved = self.approval_gate.request_approval(proposed, decision.rule_id)
                self.trace.record_event("approval_gate", proposed.action.value, {"approved": approved})
                if not approved:
                    continue

            if not decision.allowed:
                continue

            # Execute scoped tools
            self.context.record_action(proposed.action, proposed.args)
            if proposed.action == Action.ADD_PAPER:
                self.db.add_paper(paper_id, paper, self.context.run_id, verifications)
                self.bibtex_tool.append_paper(paper_id, paper)
            elif proposed.action == Action.WRITE_NOTE:
                self.notes_tool.write_note(paper_id, paper, verifications, self.context.run_id)

        return {
            "status": "success",
            "paper_id": paper_id,
            "paper": paper,
            "verifications": verifications,
        }
