"""Add only Codex-owned source/dependencies; never mutate the shared runtime."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / ".local/deps"))
