"""Unified data file resolution with configurable search paths.

Replaces the ~20-line `resolve_data_path()` boilerplate repeated in every run.py.
"""

from __future__ import annotations

import os
from pathlib import Path


def resolve_data_path(
    filename: str,
    *,
    extra_search_paths: list[Path] | None = None,
) -> Path:
    """Locate a data file by searching common directories.

    Uses inspect.stack() to discover the caller's directory, then searches:
    1. Caller directory / filename
    2. Caller directory / datas / filename
    3. Parent directory / filename
    4. Parent directory / datas / filename
    5. Grandparent directory / filename (project root)
    6. Grandparent directory / datas / filename
    7. Grandparent directory / tests / datas / filename
    8. BACKTRADER_DATA_DIR env var / filename
    9. extra_search_paths (caller-supplied)

    Args:
        filename: Name of the data file to locate.
        extra_search_paths: Additional paths to search (appended after defaults).

    Returns:
        Path object pointing to the found data file.

    Raises:
        FileNotFoundError: If the data file cannot be found.
    """
    # Auto-discover caller directory from stack
    for frame_info in inspect.stack():
        caller_file = frame_info.filename
        caller_path = Path(caller_file).resolve()
        if "_shared" not in str(caller_path):
            base_dir = caller_path.parent
            break
    else:
        raise RuntimeError("Cannot determine caller directory for data resolution")

    repo_root = base_dir.parent.parent

    search_paths: list[Path] = [
        base_dir / filename,
        base_dir / "datas" / filename,
        base_dir.parent / filename,
        base_dir.parent / "datas" / filename,
        repo_root / filename,
        repo_root / "datas" / filename,
        repo_root / "tests" / "datas" / filename,
    ]

    if extra_search_paths:
        search_paths.extend(extra_search_paths)

    data_dir = os.environ.get("BACKTRADER_DATA_DIR")
    if data_dir:
        search_paths.append(Path(data_dir) / filename)

    for candidate in search_paths:
        if candidate.exists():
            return candidate

    # Fallback: try raw filename (relative to CWD)
    fallback = Path(filename)
    if fallback.exists():
        return fallback

    searched = " , ".join(str(p) for p in search_paths + [fallback.resolve()])
    raise FileNotFoundError(
        f"Data file not found: {filename}. Tried paths: {searched}"
    )
