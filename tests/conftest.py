"""Conftest for pytest fixtures."""

import sys
from pathlib import Path

# Add src directory to path so imports work
repo_root = Path(__file__).parent.parent
sys.path.insert(0, str(repo_root / "src"))
