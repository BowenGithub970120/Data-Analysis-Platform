#!/usr/bin/env python
"""V4: Robust batch transformation supporting both inline and imported boilerplate.

Handles two patterns:
- Pattern A: load_config/resolve_data_path defined as local functions (most files)
- Pattern B: load_config imported from strategy module, resolve_data_path local (35 files)
"""

from __future__ import annotations

import ast
from pathlib import Path

LIB_DIR = Path(__file__).resolve().parent.parent


def find_block_end_by_paren(lines: list[str], start_line: int) -> int | None:
    """Find end of a parenthesized block by counting parens."""
    depth = 0
    for i in range(start_line, len(lines)):
        line = lines[i]
        depth += line.count("(") - line.count(")")
        if depth == 0 and i > start_line:
            return i + 1
    return None


def find_analyzer_block(lines: list[str]) -> tuple[int | None, int | None]:
    """Find analyzer add lines (handles multi-line calls)."""
    start = None
    end = None
    in_block = False
    for i, line in enumerate(lines):
        if "# Add analyzers" in line or "# Attach performance analyzers" in line:
            start = i
            in_block = True
            continue
        if in_block:
            stripped = line.strip()
            if stripped.startswith("cerebro.addanalyzer"):
                end = i + 1
            elif end is not None and (stripped.startswith("#") or stripped == ""):
                in_block = False
                break
            elif end is not None and not stripped.startswith("cerebro.addanalyzer") and ")" in stripped.split("#")[0]:
                # Continuation of multi-line addanalyzer
                end = i + 1
            elif end is not None:
                # Still in continuation
                end = i + 1
            elif end is None and stripped == "":
                continue
            else:
                in_block = False
                break
    return start, end


def find_trade_logger_block(lines: list[str]) -> tuple[int | None, int | None]:
    """Find TradeLogger block from # Logging configuration to closing paren."""
    for i, line in enumerate(lines):
        if "# Logging configuration" in line:
            # Find cerebro.addobserver( line
            for j in range(i, min(i + 5, len(lines))):
                if "cerebro.addobserver(" in lines[j]:
                    end = find_block_end_by_paren(lines, j)
                    return i, end
            break
    return None, None


def find_result_block(lines: list[str]) -> tuple[int | None, int | None]:
    """Find cerebro.run() line and assertion start."""
    run_line = None
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped == "results = cerebro.run()" or stripped == "cerebro.run()":
            run_line = i
            break
        if "results = cerebro.run(" in stripped:
            run_line = i
            break

    if run_line is None:
        return None, None

    # Find assertion start
    for i in range(run_line + 1, len(lines)):
        stripped = lines[i].strip()
        if stripped.startswith("# **Critical**") or stripped.startswith("# Assert"):
            return run_line, i
        if stripped.startswith("assert "):
            return run_line, i

    return run_line, None


def detect_extracted_vars(lines: list[str], run_line: int, assertion_start: int) -> list[str]:
    """Detect which variables are extracted between run() and assertions."""
    if run_line is None or assertion_start is None:
        return []
    block = "\n".join(lines[run_line:assertion_start])
    vars_found = []
    for var in ["sharpe_ratio", "annual_return", "max_drawdown", "total_trades", "trade_num", "final_value"]:
        if var in block:
            vars_found.append(var)
    return vars_found


def transform_file(filepath: Path) -> str | None:
    """Transform a single run.py. Returns new content or None on error."""
    content = filepath.read_text(encoding="utf-8")
    lines = content.split("\n")

    # Parse with AST
    try:
        tree = ast.parse(content)
    except SyntaxError as e:
        print(f"    SKIP: Original has syntax error: {e}")
        return None

    func_ranges = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            func_ranges[node.name] = (node.lineno - 1, node.end_lineno)

    # Must have at least resolve_data_path as a local function
    if "resolve_data_path" not in func_ranges:
        print("    SKIP: No resolve_data_path function")
        return None

    has_local_load_config = "load_config" in func_ranges
    has_local_resolve_data = "resolve_data_path" in func_ranges
    run_range = func_ranges.get("run")

    if run_range is None:
        print("    SKIP: No run() function")
        return None

    # Detect characteristics
    prefix = "my_" if ('_name="my_' in content or "_name='my_" in content) else ""
    rnorm_key = "rnorm100" if "rnorm100" in content else "rnorm"
    has_sharpe_kwargs = "annualize=True" in content
    add_total_value = (
        "bt.analyzers.TotalValue" in content
        or '_name="my_value"' in content
        or "_name='my_value'" in content
        or '_name="total_value"' in content
    )

    # Find blocks to replace
    resolve_data_range = func_ranges["resolve_data_path"]
    load_config_range = func_ranges.get("load_config")
    analyzer_start, analyzer_end = find_analyzer_block(lines)
    trade_logger_start, trade_logger_end = find_trade_logger_block(lines)
    run_line, assertion_start = find_result_block(lines)
    extracted_vars = detect_extracted_vars(lines, run_line, assertion_start) if run_line and assertion_start else []

    # Find custom function range (data loading functions between boilerplate and run)
    custom_funcs_start = None
    for name, (start, end) in sorted(func_ranges.items(), key=lambda x: x[1][0]):
        if name not in ("load_config", "resolve_data_path", "run"):
            if custom_funcs_start is None:
                custom_funcs_start = start
            break

    # Build new file
    new_lines = []

    # --- Section 1: Header (before first function) ---
    first_func_line = min(r[0] for r in func_ranges.values())

    for i in range(0, first_func_line):
        new_lines.append(lines[i])

    # --- Section 2: Add _shared imports ---
    # Determine what to import from _shared
    shared_imports = ["resolve_data_path"]
    if not has_local_load_config:
        # load_config is already imported from strategy module - keep it
        pass
    else:
        shared_imports.insert(0, "load_config")

    shared_imports.extend(["add_standard_analyzers", "add_trade_logger", "run_and_report"])

    new_lines.append("")
    new_lines.append("import sys")
    new_lines.append("")
    new_lines.append("# Shared utilities (replaces ~100 lines of boilerplate)")
    new_lines.append("sys.path.insert(0, str(Path(__file__).resolve().parent.parent))")
    new_lines.append(f"from _shared import {', '.join(shared_imports)}")
    new_lines.append("")

    # --- Section 3: Custom functions ---
    # Copy everything from after resolve_data_path to before run()
    if custom_funcs_start is not None:
        for i in range(custom_funcs_start, run_range[0]):
            new_lines.append(lines[i])
    elif has_local_load_config:
        # No custom functions - copy from after resolve_data_path to run()
        after_resolve = resolve_data_range[1]
        # Skip blank lines
        while after_resolve < run_range[0] and lines[after_resolve].strip() == "":
            after_resolve += 1
        for i in range(after_resolve, run_range[0]):
            new_lines.append(lines[i])

    # --- Section 4: run() function ---
    run_start, run_end = run_range

    # Find docstring end
    docstring_end = run_start
    if run_start + 1 < len(lines):
        next_line = lines[run_start + 1].strip()
        if next_line.startswith('"""') or next_line.startswith("'''"):
            if next_line.count('"""') >= 2 or next_line.count("'''") >= 2:
                docstring_end = run_start + 1
            else:
                for j in range(run_start + 2, run_end):
                    if '"""' in lines[j] or "'''" in lines[j]:
                        docstring_end = j
                        break

    # Add function signature + docstring
    for i in range(run_start, docstring_end + 1):
        new_lines.append(lines[i])

    # Body start (after docstring)
    body_start = docstring_end + 1
    while body_start < run_end and lines[body_start].strip() == "":
        new_lines.append("")
        body_start += 1

    # Process body line by line
    i = body_start
    while i < run_end:
        line = lines[i]

        # Handle analyzer block
        if analyzer_start is not None and i == analyzer_start:
            indent = "    "
            if has_sharpe_kwargs:
                new_lines.append(
                    f'{indent}add_standard_analyzers(cerebro, prefix="{prefix}", add_total_value={add_total_value}, sharpe_kwargs={{"annualize": True, "riskfreerate": 0.0}})'
                )
            else:
                new_lines.append(
                    f'{indent}add_standard_analyzers(cerebro, prefix="{prefix}", add_total_value={add_total_value})'
                )
            i = analyzer_end
            continue

        # Handle TradeLogger block
        if trade_logger_start is not None and i == trade_logger_start:
            new_lines.append("    add_trade_logger(cerebro)")
            i = trade_logger_end
            continue

        # Handle run_line (replace result extraction + printing)
        if run_line is not None and i == run_line:
            # Remove preceding print line if it's "Starting backtest" or "Running"
            prev_line = lines[i - 1].strip() if i > 0 else ""
            if (
                "Starting backtest" in prev_line
                or "Running" in prev_line
                or 'print(f"\\nRunning' in prev_line
                or 'print("\\nRunning' in prev_line
            ):
                if new_lines and ("Starting backtest" in new_lines[-1] or "Running" in new_lines[-1]):
                    new_lines.pop()

            new_lines.append("")
            new_lines.append("    # Run backtest and get results")
            new_lines.append(f'    results = run_and_report(cerebro, prefix="{prefix}", rnorm_key="{rnorm_key}")')
            new_lines.append('    strat = results["strat"]')

            # Unpack variables used in assertions
            for var in extracted_vars:
                if var == "trade_num":
                    new_lines.append(f'    {var} = results["total_trades"]')
                else:
                    new_lines.append(f'    {var} = results["{var}"]')

            if assertion_start is not None:
                i = assertion_start
            else:
                i += 1
            continue

        # Keep all other lines
        new_lines.append(line)
        i += 1

    # --- Section 5: if __name__ block ---
    main_start = None
    for i in range(run_end, len(lines)):
        if lines[i].strip().startswith("if __name__"):
            main_start = i
            break

    if main_start is not None:
        new_lines.append("")
        new_lines.append("")
        for i in range(main_start, len(lines)):
            new_lines.append(lines[i])

    return "\n".join(new_lines)


def main():
    """Transform all run.py files."""
    files = sorted(LIB_DIR.glob("*/run.py"))
    exclude = {"_shared", "002_dual_ma", "019_arbitrage", "043_signals"}
    files = [f for f in files if f.parent.name not in exclude]

    print(f"Found {len(files)} files to transform")

    errors = []
    success = 0

    for fp in files:
        dirname = fp.parent.name
        try:
            new_content = transform_file(fp)
            if new_content is None:
                print(f"  {dirname}: SKIP")
                errors.append(dirname)
                continue

            # Syntax check
            try:
                ast.parse(new_content)
            except SyntaxError as e:
                print(f"  {dirname}: SYNTAX ERROR - {e}")
                errors.append(dirname)
                continue

            # Write back
            fp.write_text(new_content, encoding="utf-8")
            print(f"  {dirname}: OK")
            success += 1

        except Exception as e:
            print(f"  {dirname}: FAIL - {e}")
            errors.append(dirname)

    print(f"\nResults: {success} succeeded, {len(errors)} failed")
    if errors:
        print(f"Failed ({len(errors)}): {errors[:10]}...")


if __name__ == "__main__":
    main()
