#!/usr/bin/env python
"""Batch transform all library run.py files to use _shared/ utilities.

This script performs surgical edits on each run.py instead of wholesale
regex replacement. It preserves unique code (data loading, strategy imports,
assertions) while replacing boilerplate sections.

Usage:
    cd backend/backtrader_engine/strategies/library
    python _shared/bulk_transform.py --dry-run    # preview changes
    python _shared/bulk_transform.py --write       # apply changes
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

LIB_DIR = Path(__file__).resolve().parent.parent

# Already transformed manually in previous step
ALREADY_DONE = {"002_dual_ma", "019_arbitrage", "043_signals"}

IMPORT_BLOCK = """import sys
from pathlib import Path

# Allow `from _shared import ...` when run as standalone script
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from _shared import (
    load_config,
    resolve_data_path,
    create_cerebro,
    add_standard_analyzers,
    add_trade_logger,
    run_and_report,
)
"""


def detect_analyzer_prefix(text: str) -> str:
    """Detect analyzer naming prefix: 'my_' or ''."""
    if "my_sharpe" in text or "my_trade" in text:
        return "my_"
    return ""


def detect_rnorm_key(text: str) -> str:
    """Detect which key is used for annual return: 'rnorm' or 'rnorm100'."""
    if "rnorm100" in text:
        return "rnorm100"
    return "rnorm"


def transform_file(filepath: Path) -> tuple[str, int, int, str, str]:
    """Transform a single run.py via surgical line-level edits.

    Returns (new_text, old_lines, new_lines, prefix, rnorm_key).
    """
    original = filepath.read_text(encoding="utf-8")
    old_lines = original.count("\n")
    lines = original.split("\n")

    prefix = detect_analyzer_prefix(original)
    rnorm_key = detect_rnorm_key(original)

    # --- Phase 1: Build output lines by skipping boilerplate sections ---

    new_lines: list[str] = []
    i = 0
    n = len(lines)

    # Track state for multi-line skipping
    skipping = False
    skip_until_dedent = False
    base_indent = 0

    # Find where to insert _shared imports
    import_insert_pos = None

    while i < n:
        line = lines[i]

        # --- Detect import insertion point ---
        # Insert after shebang, coding line, docstring, and __future__ imports
        if import_insert_pos is None:
            stripped = line.strip()
            if (
                stripped.startswith("#!")
                or stripped.startswith("# -*- coding")
                or stripped.startswith('"""')
                or stripped.startswith("from __future__")
                or stripped.startswith("#")  # comment after shebang
            ):
                i += 1
                # Check if next line closes docstring
                if i < n and lines[i].strip() == '"""':
                    new_lines.append(line)
                    new_lines.append(lines[i])
                    i += 1
                else:
                    new_lines.append(line)
                continue
            else:
                # Insert _shared imports here
                import_insert_pos = len(new_lines)
                # Don't add the current line yet, we'll add imports first

        # --- Skip: load_config() function definition ---
        if line.strip().startswith("def load_config():"):
            # Skip until we find a non-indented line or next def
            i += 1
            while i < n:
                l = lines[i]
                if l.strip() == "" or (l.strip() and not l[0].isspace()):
                    break
                i += 1
            # Skip blank lines after the function
            while i < n and lines[i].strip() == "":
                i += 1
            continue

        # --- Skip: resolve_data_path() function definition ---
        if line.strip().startswith("def resolve_data_path("):
            i += 1
            while i < n:
                l = lines[i]
                if l.strip() == "" or (l.strip() and not l[0].isspace()):
                    break
                i += 1
            while i < n and lines[i].strip() == "":
                i += 1
            continue

        # --- Skip: BASE_DIR definition ---
        if line.strip().startswith("BASE_DIR ") or line.strip().startswith("BASE_DIR="):
            i += 1
            while i < n and lines[i].strip() == "":
                i += 1
            continue

        # --- Skip: import yaml line ---
        if line.strip() in ("import yaml",):
            i += 1
            continue

        # --- Skip: import os line (check if still needed elsewhere) ---
        if line.strip() in ("import os",):
            # Keep if os is used for anything besides os.path (which is now in _shared)
            remaining = "\n".join(lines[i + 1 :])
            if "os." not in remaining or remaining.count("os.") == remaining.count("os.path."):
                i += 1
                continue

        # --- Skip: from pathlib import Path (we add our own) ---
        if line.strip() in ("from pathlib import Path",):
            # Check if there's another 'from pathlib import Path' later (duplicate)
            remaining = "\n".join(lines[i + 1 :])
            if "from pathlib import Path" in remaining:
                i += 1
                continue

        # --- Replace: TradeLogger observer block ---
        if "# Logging configuration" in line or ("log_dir" in line and "os.path.join" in line and "logs" in line):
            # Find the start of this block
            block_start = i
            # Scan backwards for comment before it
            while block_start > 0 and (
                lines[block_start - 1].strip().startswith("#") or lines[block_start - 1].strip() == ""
            ):
                block_start -= 1

            # Remove already-added lines from new_lines up to block_start
            # We need to find how many lines we've already added
            indent = len(line) - len(line.lstrip())

            # Find the end of the TradeLogger block
            j = i
            paren_depth = 0
            found_open = False
            while j < n:
                l = lines[j]
                if "cerebro.addobserver(" in l:
                    found_open = True
                if found_open:
                    paren_depth += l.count("(") - l.count(")")
                if found_open and paren_depth <= 0 and ")" in l:
                    j += 1
                    break
                j += 1

            # Also skip preceding blank lines
            while j < n and lines[j].strip() == "":
                j += 1

            # Add replacement
            new_lines.append(" " * indent + "add_trade_logger(cerebro)")
            i = j
            continue

        # --- Replace: Analyzer addition block ---
        if "cerebro.addanalyzer(" in line and "# Add" not in line.split("cerebro.addanalyzer")[0].strip():
            # Check if this is the first of a series of addanalyzer calls
            block_start = i
            # Include preceding comment if it's about analyzers
            if block_start > 0 and (
                "analyzer" in lines[block_start - 1].lower()
                or "Add " in lines[block_start - 1]
                or "Attach" in lines[block_start - 1]
            ):
                block_start -= 1

            indent = len(line) - len(line.lstrip())

            # Skip all consecutive addanalyzer lines
            j = i
            while j < n and "cerebro.addanalyzer(" in lines[j]:
                j += 1
            while j < n and lines[j].strip() == "":
                j += 1

            # Add replacement
            if prefix:
                new_lines.append(" " * indent + f'add_standard_analyzers(cerebro, prefix="{prefix}")')
            else:
                new_lines.append(" " * indent + 'add_standard_analyzers(cerebro, prefix="")')
            i = j
            continue

        # --- Replace: cerebro.run() + result extraction + printing block ---
        if "results = cerebro.run()" in line or "results=cerebro.run()" in line:
            indent = len(line) - len(line.lstrip())

            # Find the start of run-and-print block (may include a print before run)
            block_start = i
            # Scan up for "Starting backtest" print
            scan = i - 1
            while scan >= 0 and lines[scan].strip() == "":
                scan -= 1
            if scan >= 0 and ("print" in lines[scan] and "backtest" in lines[scan].lower()):
                block_start = scan

            # Find the end: scan forward past result extraction and printing
            j = i + 1  # skip the run() line itself
            # Skip strat = results[0]
            while j < n and lines[j].strip() == "":
                j += 1
            if j < n and "strat" in lines[j] and "results[" in lines[j]:
                j += 1

            # Skip all result extraction lines (get_analysis, broker.getvalue, etc.)
            while j < n:
                l = lines[j]
                stripped = l.strip()
                if stripped == "":
                    j += 1
                    continue
                if (
                    any(
                        kw in stripped
                        for kw in [
                            "get_analysis()",
                            "getvalue()",
                            "getbyname(",
                            "sharpe_ratio",
                            "annual_return",
                            "max_drawdown",
                            "trade_analysis",
                            "total_trades",
                            "final_value",
                            "buy_count",
                            "sell_count",
                        ]
                    )
                    and not stripped.startswith("print")
                    and not stripped.startswith("assert")
                ):
                    j += 1
                    continue
                break

            # Skip print results block
            while j < n:
                l = lines[j]
                stripped = l.strip()
                if stripped == "":
                    j += 1
                    continue
                if any(
                    kw in stripped
                    for kw in [
                        'print("="',
                        "print('='",
                        "print(f",
                        'print("',
                        "Backtest Results",
                        "bar_num:",
                        "buy_count:",
                        "sell_count:",
                        "sharpe_ratio:",
                        "annual_return:",
                        "max_drawdown:",
                        "total_trades:",
                        "final_value:",
                    ]
                ) and not stripped.startswith("assert"):
                    j += 1
                    continue
                break

            # Add replacement
            title = "Backtest Results"
            new_lines.append(
                " " * indent
                + f'results = run_and_report(cerebro, title="{title}", prefix="{prefix}", rnorm_key="{rnorm_key}")'
            )
            new_lines.append(" " * indent + 'strat = results["strat"]')
            i = j
            continue

        # --- Skip: if __name__ == "__main__" print header lines ---
        if line.strip().startswith('if __name__ == "__main__":'):
            indent = len(line) - len(line.lstrip())
            new_lines.append(line)
            i += 1
            # Skip the print separator lines that follow
            while (
                i < n
                and lines[i].strip()
                in (
                    "",
                    'print("=" * 60)',
                    "print('=' * 60)",
                )
                or (
                    i < n
                    and lines[i].strip().startswith("print(")
                    and any(kw in lines[i].lower() for kw in ["backtest", "strategy", "test"])
                )
            ):
                i += 1
            # Add the simple run() call
            new_lines.append(" " * (indent + 4) + "run()")
            continue

        # --- Keep everything else ---
        new_lines.append(line)
        i += 1

    # --- Phase 2: Insert _shared imports ---
    text = "\n".join(new_lines)

    # Find insertion point: after shebang, coding, docstring, __future__
    insert_lines = text.split("\n")
    final_lines = []
    inserted = False
    after_docstring = False
    docstring_lines = 0

    for idx, line in enumerate(insert_lines):
        final_lines.append(line)

        if inserted:
            continue

        # Track if we're in/past a docstring
        if line.strip().startswith('"""') or line.strip().startswith("'''"):
            if docstring_lines == 0:
                docstring_lines += 1
                # Check if single-line docstring
                if line.strip().count('"""') >= 2 or line.strip().count("'''") >= 2:
                    docstring_lines = 2
            else:
                docstring_lines += 1

        # After coding line + docstring, insert
        if (
            line.strip().startswith("# -*- coding")
            or (docstring_lines >= 2 and not line.strip().startswith('"""') and not line.strip().startswith("'''"))
        ) and not inserted:
            # Wait for the next non-comment non-empty non-future line
            continue

        if line.strip().startswith("from __future__"):
            continue

        # Now we're past all preamble - insert
        if not inserted and line.strip() and not line.strip().startswith("#"):
            final_lines.insert(len(final_lines), "")
            final_lines.insert(len(final_lines), IMPORT_BLOCK.rstrip())
            inserted = True

    text = "\n".join(final_lines)

    # --- Phase 3: Clean up ---
    # Remove duplicate blank lines
    text = re.sub(r"\n{4,}", "\n\n\n", text)
    # Ensure file ends with newline
    text = text.rstrip() + "\n"

    new_lines_count = text.count("\n")

    return text, old_lines, new_lines_count, prefix, rnorm_key


def main():
    write = "--write" in sys.argv
    dry_run = "--dry-run" in sys.argv or not write

    dirs = sorted(d for d in LIB_DIR.iterdir() if d.is_dir() and d.name != "_shared" and d.name not in ALREADY_DONE)

    total_old = 0
    total_new = 0
    files_processed = 0
    files_failed = 0

    for d in dirs:
        run_py = d / "run.py"
        if not run_py.exists():
            continue

        try:
            new_text, old_lines, new_lines, prefix, rnorm_key = transform_file(run_py)
            total_old += old_lines
            total_new += new_lines
            files_processed += 1

            if dry_run:
                print(
                    f"  [WOULD MODIFY] {d.name}/run.py  {old_lines} → {new_lines} lines  prefix={prefix}  rnorm={rnorm_key}"
                )
            else:
                run_py.write_text(new_text, encoding="utf-8")
                print(
                    f"  [MODIFIED] {d.name}/run.py  {old_lines} → {new_lines} lines  prefix={prefix}  rnorm={rnorm_key}"
                )
        except Exception as e:
            files_failed += 1
            print(f"  [FAILED] {d.name}/run.py: {e}")
            import traceback

            traceback.print_exc()

    print(f"\n{'Would modify' if dry_run else 'Modified'}: {files_processed} files")
    print(f"Failed: {files_failed}")
    print(f"Lines: {total_old} → {total_new} (saved {total_old - total_new})")
    if files_processed:
        print(f"Average: {total_old / files_processed:.0f} → {total_new / files_processed:.0f} lines")

    if dry_run:
        print("\nRun with --write to apply changes.")


if __name__ == "__main__":
    main()
