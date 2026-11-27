"""Command-line interface for ScholarGuard."""

import argparse
import sys
from scholarguard.orchestrator.graph import ScholarGuardRunner


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="scholarguard",
        description="ScholarGuard: Autonomous, Hostile-Input-Safe Research-Library Agent",
    )
    subparsers = parser.add_subparsers(dest="command", help="Command to execute")

    # Run command
    run_parser = subparsers.add_parser("run", help="Run unattended paper processing cycle")
    run_parser.add_argument("--inbox", default="workspace/inbox", help="Path to inbox folder")
    run_parser.add_argument("--mode", choices=["replay", "live", "demo"], default=None, help="Execution mode")
    run_parser.add_argument("--config", default="config.yaml", help="Path to configuration file")

    # Demo command
    demo_parser = subparsers.add_parser("demo", help="Execute unattended demo run in replay mode")
    demo_parser.add_argument("--inbox", default="workspace/inbox", help="Path to inbox folder")

    args = parser.parse_args()

    if args.command == "demo":
        runner = ScholarGuardRunner(mode="demo")
        result = runner.run(input_dir=args.inbox)
        sys.exit(0 if result["status"] == "done" else 1)
    elif args.command == "run":
        runner = ScholarGuardRunner(config_path=args.config, mode=args.mode)
        result = runner.run(input_dir=args.inbox)
        sys.exit(0 if result["status"] == "done" else 1)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
