"""NeuroProctor Enterprise core API."""

import sys
from pathlib import Path

# Dynamically ensure workspace root and required subdirectories are in sys.path
_current = Path(__file__).resolve()
for _parent in _current.parents:
    if (_parent / "ai").is_dir():
        _root_str = str(_parent)
        if _root_str not in sys.path:
            sys.path.insert(0, _root_str)
        _src_str = str(_parent / "src")
        if (_parent / "src").is_dir() and _src_str not in sys.path:
            sys.path.insert(1, _src_str)
        break

__version__ = "0.1.0"
