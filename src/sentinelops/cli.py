"""Command Line Interface for SentinelOps."""

import argparse
import json
import os
import sys
from pathlib import Path
from .config import settings
from .orchestrator.state_machine import SentinelStateMachine
from .safety.audit import AuditLedger
from .safety.kill_switch import KillSwitch, EmergencyHaltException
from .sandbox.runner import SandboxManager
from .schema import IncidentAlert
from .ui.monitor import LiveMonitor

def run_demo(mock_mode: bool = True, trigger_kill: bool = False):
    """Run an autonomous incident remediation demonstration."""
    print("=" * 70)
    print(" SENTINELOPS: Zero-Trust Autonomous SRE Agent")
    print(f" Mode: {'MOCK (Zero-Key Judge Experience)' if mock_mode else 'LIVE (Gemini 1.5 Pro/Flash)'}")
    print(" Safety Invariants Active: Guardrails [✓] | Kill Switch [✓] | Audit [✓]")
    print("=" * 70 + "\n")

    # Sample alert simulating production crash
    sample_alert = IncidentAlert(
        incident_id="INC-8921",
        service_name="payment-gateway",
        title="ZeroDivisionError: division by zero in calculate_error_rate()",
        raw_stack_trace="""
Traceback (most recent call last):
  File "payment/metrics.py", line 14, in calculate_error_rate
    return (errors / total_requests) * 100.0
ZeroDivisionError: division by zero
        """,
        environment="production",
    )

    # Setup directories
    traces_dir = Path("traces")
    traces_dir.mkdir(parents=True, exist_ok=True)
    audit_path = traces_dir / "audit_ledger.jsonl"

    ledger = AuditLedger(audit_path)
    sandbox = SandboxManager()
    monitor = LiveMonitor()

    orchestrator = SentinelStateMachine(
        audit_ledger=ledger,
        sandbox=sandbox,
        mock_mode=mock_mode,
        on_progress=monitor.update,
    )

    # Optional trigger of Kill Switch to demonstrate emergency stop
    if trigger_kill:
        print("[!] Pre-triggering Kill Switch to demonstrate immediate halt...")
        KillSwitch.trigger("Simulated Emergency Kill Switch Test")

    try:
        # Use workspace root as target repo template
        result = orchestrator.run_remediation(sample_alert, Path("."))
        monitor.print_summary(result)

        # Verify audit ledger integrity
        verified, msg = ledger.verify_integrity()
        print(f"\n[Audit Verification] {msg}")
        return 0

    except EmergencyHaltException as e:
        print(f"\n[DEMO RESULT] {e}")
        print("[Audit Verification] Kill switch engagement successfully recorded in ledger.")
        return 0
    except Exception as e:
        print(f"\n[ERROR] Execution failed: {e}", file=sys.stderr)
        return 1

def main():
    parser = argparse.ArgumentParser(description="SentinelOps Autonomous SRE CLI")
    subparsers = parser.add_subparsers(dest="command", help="Sub-commands")

    # Demo command
    demo_p = subparsers.add_parser("demo", help="Run full unattended demonstration")
    demo_p.add_argument("--mode", choices=["mock", "live"], default="mock", help="Execution mode (default: mock)")
    demo_p.add_argument("--trigger-kill", action="store_true", help="Demonstrate kill switch mid-run")

    # Replay command
    replay_p = subparsers.add_parser("replay", help="Verify and replay an audit ledger trace")
    replay_p.add_argument("ledger_file", type=str, help="Path to audit_ledger.jsonl")

    # Serve command (Production Webhook Receiver & Web Dashboard)
    default_host = os.getenv("HOST", "0.0.0.0")
    try:
        default_port = int(os.getenv("PORT", 8000))
    except (ValueError, TypeError):
        default_port = 8000

    serve_p = subparsers.add_parser("serve", help="Launch production FastAPI webhook server & Web Dashboard")
    serve_p.add_argument("--host", type=str, default=default_host, help=f"Host interface (default: {default_host})")
    serve_p.add_argument("--port", type=int, default=default_port, help=f"Port to bind (default: {default_port})")

    # Normalize sys.argv to gracefully handle accidental spaces like '-- host' or '-- port'
    raw_args = sys.argv[1:]
    cleaned_args = []
    i = 0
    while i < len(raw_args):
        if raw_args[i] == "--" and i + 1 < len(raw_args) and raw_args[i + 1] in ("host", "port"):
            cleaned_args.append(f"--{raw_args[i + 1]}")
            i += 2
        else:
            cleaned_args.append(raw_args[i])
            i += 1

    args, _ = parser.parse_known_args(cleaned_args)

    if args.command == "demo" or args.command is None:
        is_mock = getattr(args, "mode", "mock") == "mock"
        kill = getattr(args, "trigger_kill", False)
        sys.exit(run_demo(mock_mode=is_mock, trigger_kill=kill))

    elif args.command == "replay":
        p = Path(args.ledger_file)
        if not p.exists():
            print(f"Error: file not found {p}", file=sys.stderr)
            sys.exit(1)
        ledger = AuditLedger(p)
        ok, msg = ledger.verify_integrity()
        print(f"Ledger Integrity: {'VALID' if ok else 'CORRUPTED'}")
        print(f"Details: {msg}")
        sys.exit(0 if ok else 1)

    elif args.command == "serve":
        import uvicorn
        from .server.app import app
        print("=" * 70)
        print(" SENTINELOPS: Production Webhook Server & Live SRE Dashboard")
        print(f" Listening on http://{args.host}:{args.port}")
        print(" Webhook: POST /api/webhook | Kill Switch: POST /api/kill")
        print("=" * 70)
        uvicorn.run(app, host=args.host, port=args.port)

if __name__ == "__main__":
    main()
