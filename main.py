import sys
from pathlib import Path

# Ensure src/ is on sys.path so sentinelops can be imported anywhere
src_path = Path(__file__).resolve().parent / "src"
if str(src_path) not in sys.path:
    sys.path.insert(0, str(src_path))

from sentinelops.cli import main

if __name__ == "__main__":
    main()
