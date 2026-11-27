"""Filesystem watcher for workspace/inbox/ using watchdog."""

import time
from pathlib import Path
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from scholarguard.orchestrator.graph import ScholarGuardRunner


class InboxHandler(FileSystemEventHandler):
    """Handles new file events in workspace/inbox/."""

    def __init__(self, runner: ScholarGuardRunner):
        self.runner = runner

    def on_created(self, event):
        if event.is_directory:
            return
        p = Path(event.src_path)
        if p.name.startswith("."):
            return
        print(f"[Trigger] New file detected in inbox: {p.name}")
        # Allow file write to settle
        time.sleep(1.0)
        self.runner.run()


def start_folder_watcher(inbox_dir: str = "workspace/inbox") -> None:
    """Start watching inbox folder indefinitely."""
    p = Path(inbox_dir)
    p.mkdir(parents=True, exist_ok=True)
    runner = ScholarGuardRunner()

    event_handler = InboxHandler(runner)
    observer = Observer()
    observer.schedule(event_handler, str(p), recursive=False)
    observer.start()
    print(f"[*] Watching {inbox_dir} for new papers... (Press Ctrl+C to stop)")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()
