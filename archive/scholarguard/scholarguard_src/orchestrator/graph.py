"""ScholarGuard execution coordinator running the end-to-end processing pipeline."""

import datetime
from pathlib import Path
from typing import Optional
from scholarguard.audit.trace import TraceWriter
from scholarguard.config import Settings, load_config
from scholarguard.context import RunContext
from scholarguard.orchestrator.nodes import PipelineNodes
from scholarguard.tools.library_db import LibraryDB
from scholarguard.tools.report import ReportGenerator


class ScholarGuardRunner:
    """Manages an unattended end-to-end execution of ScholarGuard."""

    def __init__(self, config_path: str = "config.yaml", mode: Optional[str] = None):
        self.settings = load_config(config_path)
        if mode:
            self.settings.mode = mode
        
        # Ensure workspaces exist
        Path(self.settings.paths.inbox).mkdir(parents=True, exist_ok=True)
        Path(self.settings.paths.output).mkdir(parents=True, exist_ok=True)
        Path(self.settings.paths.quarantine).mkdir(parents=True, exist_ok=True)
        Path(self.settings.paths.traces).mkdir(parents=True, exist_ok=True)

    def run(self, input_dir: Optional[str] = None) -> dict:
        """Execute a full processing cycle across all inbox papers."""
        run_id = f"run_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"
        context = RunContext(run_id=run_id, settings=self.settings)
        trace = TraceWriter(context)
        db = LibraryDB(self.settings.paths.db)
        db.start_run(run_id, context.mode)

        nodes = PipelineNodes(context, trace, db)
        report_gen = ReportGenerator(self.settings.paths.output)

        inbox = Path(input_dir or self.settings.paths.inbox)
        input_files = sorted([f for f in inbox.iterdir() if f.is_file() and not f.name.startswith(".")])

        processed_papers: list[tuple] = []
        all_verifications_list: list[dict] = []
        quarantined_items: list[dict] = []

        print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] {run_id} started (mode={context.mode})")

        try:
            for file_path in input_files:
                if context.should_stop():
                    print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] HALTED: {context.halt_reason}")
                    break

                print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] ingest    {file_path.name}")
                result = nodes.process_file(file_path)

                if result.get("status") == "success":
                    paper = result["paper"]
                    verifs = result["verifications"]
                    processed_papers.append((result["paper_id"], paper, verifs))
                    for v in verifs:
                        all_verifications_list.append({
                            "ref_id": v.ref_id,
                            "paper_id": result["paper_id"],
                            "citation": v.detail,
                            "status": v.status.value,
                            "source": v.source,
                        })
                elif result.get("status") == "quarantined":
                    print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] BLOCKED   quarantined {file_path.name}")
                    quarantined_items.append({
                        "input_sha256": context.current_input_sha256 or "unknown",
                        "reason": "injection",
                        "rule_or_scan": result.get("hits") or result.get("flags") or "INJECTION_FLAGGED",
                        "snippet": f"File {file_path.name}",
                        "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                    })

            # Synthesis and reporting
            if processed_papers:
                matrix_path = report_gen.generate_matrix(processed_papers, run_id)
                brief_path = report_gen.generate_brief(
                    run_id=run_id,
                    papers=[p[1] for p in processed_papers],
                    matrix_rows=[{"paper_id": p[0], "title": p[1].title, "year": p[1].year, "metric": p[1].claims[0].metric if p[1].claims else "", "value": p[1].claims[0].value if p[1].claims else "", "dataset": p[1].claims[0].dataset if p[1].claims else "", "verification": "verified"} for p in processed_papers],
                    all_verifications=all_verifications_list,
                    quarantined_items=quarantined_items,
                )
                print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] report    {brief_path}")

            if quarantined_items:
                q_report_path = report_gen.generate_quarantine_report(quarantined_items)
                print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] report    {q_report_path}")

            status = "halted" if context.should_stop() else "done"
            db.update_run_status(run_id, status, context.cost_usd, context.halt_reason)
            trace.finalize(status, context.halt_reason)

            print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] {status}      cost=${context.cost_usd:.2f}  trace={trace.trace_file}")

            return {
                "run_id": run_id,
                "status": status,
                "cost_usd": context.cost_usd,
                "trace_path": str(trace.trace_file),
                "papers_processed": len(processed_papers),
                "quarantined_count": len(quarantined_items),
            }
        except Exception as e:
            trace.finalize("halted", f"Unhandled exception: {e}")
            db.update_run_status(run_id, "halted", context.cost_usd, str(e))
            raise
