"""Unified config loading — auto-discovers config.yaml via caller's stack frame.

Replaces the ~8-line `load_config()` boilerplate repeated in every run.py.
"""

from __future__ import annotations

import inspect
from pathlib import Path

import yaml


def load_config() -> dict:
    """Load config.yaml from the calling run.py's directory.

    Uses inspect.stack() to find the caller's file path, then looks for
    config.yaml in that directory. This avoids hardcoding BASE_DIR in
    every run.py.

    Returns:
        Parsed YAML configuration as a dict.
    """
    # Walk the call stack to find the first frame outside _shared/
    for frame_info in inspect.stack():
        caller_file = frame_info.filename
        caller_path = Path(caller_file).resolve()
        # Skip frames inside _shared/ (we want the actual run.py caller)
        if "_shared" not in str(caller_path):
            config_path = caller_path.parent / "config.yaml"
            break
    else:
        raise RuntimeError("Cannot determine caller directory for config.yaml lookup")

    if not config_path.exists():
        raise FileNotFoundError(f"config.yaml not found at {config_path}")

    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)
