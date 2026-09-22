"""Strip ctp and live boilerplate sections from all library/*/config.yaml.

These sections are identical across all 116 files. After stripping, they are
supplied as defaults in library_loader.py and gen_engine_strategies.py.

Usage:
    python backend/src/apps/backtest/infrastructure/backtrader_engine/strategies/library/strip_boilerplate.py

Dry-run by default. Pass --write to actually modify files.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

_LIB_DIR = Path(__file__).resolve().parent

# Match "ctp:" block: optional preceding comment/blank lines + "ctp:" + indented content
_CTP_BLOCK_RE = re.compile(
    r"(?:\n\s*#[^\n]*\n)*\nctp:\n(?:  [^\n]+\n)+",
)

# Match "live:" section: optional preceding comment/blank lines + "live:" + indented content
_LIVE_BLOCK_RE = re.compile(
    r"(?:\n\s*#[^\n]*\n)*\nlive:\n(?:  [^\n]+\n)+",
)

# Orphan comment blocks left after stripping (e.g. "# ===...CTP...===")
_ORPHAN_COMMENT_RE = re.compile(
    r"\n(?:#[^\n]*\n){2,}\n?(?=\n|\Z)",
)


def strip_boilerplate(text: str) -> tuple[str, bool]:
    """Remove ctp and live sections from config.yaml text. Returns (new_text, changed)."""
    original = text
    # Remove ctp and live content blocks
    text = _CTP_BLOCK_RE.sub("\n", text)
    text = _LIVE_BLOCK_RE.sub("\n", text)
    # Remove orphan comment blocks (2+ consecutive comment lines with no content after them)
    text = _ORPHAN_COMMENT_RE.sub("\n", text)
    # Remove a trailing blank comment separator line at end of file
    text = re.sub(r"\n# ={3,}\s*\n?$", "\n", text)
    # Clean up excessive blank lines (3+ → 2)
    text = re.sub(r"\n{3,}", "\n\n", text)
    # Ensure trailing newline
    text = text.rstrip() + "\n"
    return text, text != original


def main() -> None:
    write = "--write" in sys.argv
    dirs = sorted(d for d in _LIB_DIR.iterdir() if d.is_dir())
    changed = 0
    skipped = 0

    for d in dirs:
        config_path = d / "config.yaml"
        if not config_path.exists():
            skipped += 1
            continue
        text = config_path.read_text(encoding="utf-8")
        new_text, is_changed = strip_boilerplate(text)
        if is_changed:
            changed += 1
            if write:
                config_path.write_text(new_text, encoding="utf-8")
                print(f"  [MODIFIED] {d.name}/config.yaml")
            else:
                print(f"  [WOULD MODIFY] {d.name}/config.yaml")

    action = "Modified" if write else "Would modify"
    print(f"\n{action}: {changed}/{len(dirs)} files")
    if skipped:
        print(f"Skipped (no config.yaml): {skipped}")
    if not write and changed:
        print(f"\nRun with --write to apply changes.")

    # Verify after write
    if write:
        verify = 0
        for d in dirs:
            text = (d / "config.yaml").read_text(encoding="utf-8") if (d / "config.yaml").exists() else ""
            if "\nctp:" in text or "\nlive:" in text:
                verify += 1
                print(f"  [WARN] ctp/live still present: {d.name}")
        if verify == 0:
            print(f"\nVerified: 0 files still contain ctp/live sections.")

    sys.exit(0)


if __name__ == "__main__":
    main()
