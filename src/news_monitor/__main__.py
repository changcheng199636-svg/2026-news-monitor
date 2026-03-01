"""Main entry point for CLI."""

import sys
from pathlib import Path

# Ensure src is in path
repo_root = Path(__file__).parent.parent
sys.path.insert(0, str(repo_root / "src"))

from news_monitor.cli import cli

if __name__ == "__main__":
    cli()
