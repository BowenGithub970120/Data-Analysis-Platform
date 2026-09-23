#!/usr/bin/env python
"""V3: Minimal, safe batch transformation.

Strategy: Only replace boilerplate blocks. Keep everything else intact.
1. Replace load_config() function with _shared import
2. Replace resolve_data_path() function with _shared import
3. Replace analyzer add lines with add_standard_analyzers()
4. Replace TradeLogger block with add_trade_logger()
5. Replace result extraction + printing with run_and_report() + variable unpacking
6. Keep ALL assertions, data loading, and unique code intact.
"""

from __future__ import annotations

import ast
from pathlib import Path

LIB_DIR = Path(__file__).resolve().parent.parent


def find_block_end_by_paren(lines: list[str], start_line: int, open_str: str) -> int | None:
    """Find end of a parenthesized block by counting parens."""
    depth = 0
    for i in range(start_line, len(lines)):
        line = lines[i]
        depth += line.count("(") - line.count(")")
        if depth == 0 and i > start_line:
            return i + 1
    return None


def transform_file(filepath: Path) -> str | None:
    """Transform a single run.py. Returns new content or None on error."""
    content = filepath.read_text(encoding="utf-8")
    lines = content.split("\n")

    # Step 1: Parse with AST to find function boundaries
    try:
        tree = ast.parse(content)
    except SyntaxError as e:
        print(f"    SKIP: Original has syntax error: {e}")
        return None

    func_ranges = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            func_ranges[node.name] = (node.lineno - 1, node.end_lineno)

    if "load_config" not in func_ranges or "resolve_data_path" not in func_ranges:
        print("    SKIP: Missing boilerplate functions")
        return None

    # Step 2: Detect characteristics
    prefix = "my_" if ('_name="my_' in content or "_name='my_" in content) else ""
    rnorm_key = "rnorm100" if "rnorm100" in content else "rnorm"
    has_sharpe_kwargs = "annualize=True" in content
    add_total_value = (
        "bt.analyzers.TotalValue" in content
        or '_name="my_value"' in content
        or "_name='my_value'" in content
        or '_name="total_value"' in content
    )

    # Step 3: Find blocks to replace
    load_config_range = func_ranges["load_config"]
    resolve_data_range = func_ranges["resolve_data_path"]
    run_range = func_ranges.get("run")

    # Find analyzer block (handles multi-line addanalyzer calls)
    analyzer_start = None
    analyzer_end = None
    in_analyzer = False
    for i, line in enumerate(lines):
        if "# Add analyzers" in line or "# Attach performance analyzers" in line:
            analyzer_start = i
            in_analyzer = True
            continue
        if in_analyzer:
            stripped = line.strip()
            if stripped.startswith("cerebro.addanalyzer"):
                analyzer_end = i + 1
                # Check if this call spans multiple lines (no closing paren)
                if ")" not in stripped.split("#")[0]:
                    # Multi-line call - keep tracking
                    pass
            elif analyzer_end is not None and stripped.startswith("#"):
                # Comment line after analyzers (e.g. "# Logging configuration")
                in_analyzer = False
                break
            elif analyzer_end is not None and stripped == "":
                # Blank line after analyzers
                in_analyzer = False
                break
            elif (
                analyzer_end is not None
                and not stripped.startswith("cerebro.addanalyzer")
                and not stripped.startswith(")")
            ):
                # Continuation of a multi-line addanalyzer call
                if ")" in stripped.split("#")[0]:
                    analyzer_end = i + 1
                else:
                    analyzer_end = i + 1
            elif analyzer_end is None and stripped == "":
                continue  # blank line before first analyzer
            else:
                # Not an analyzer line
                in_analyzer = False
                break

    # Find TradeLogger block
    trade_logger_start = None
    trade_logger_end = None
    for i, line in enumerate(lines):
        if "# Logging configuration" in line:
            trade_logger_start = i
            # Find cerebro.addobserver( line
            for j in range(i, min(i + 5, len(lines))):
                if "cerebro.addobserver(" in lines[j]:
                    trade_logger_end = find_block_end_by_paren(lines, j, "(")
                    break
            break

    # Find result extraction block (from cerebro.run() to before assertions)
    run_line = None
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped == "results = cerebro.run()" or stripped == "cerebro.run()":
            run_line = i
            break
        if "results = cerebro.run(" in stripped:
            run_line = i
            break

    # Find assertion start
    assertion_start = None
    if run_line is not None:
        for i in range(run_line + 1, len(lines)):
            stripped = lines[i].strip()
            if stripped.startswith("# **Critical**") or stripped.startswith("# Assert"):
                assertion_start = i
                break
            if stripped.startswith("assert ") and assertion_start is None:
                # Verify this is actually an assertion (not inside a string)
                assertion_start = i
                break

    # Step 4: Determine result variable names used in assertions
    # These are the local variables that will be unpacked from results dict
    if run_line is not None and assertion_start is not None:
        result_block = "\n".join(lines[run_line:assertion_start])
        # Detect which variables are extracted
        extracted_vars = []
        if "sharpe_ratio" in result_block:
            extracted_vars.append("sharpe_ratio")
        if "annual_return" in result_block:
            extracted_vars.append("annual_return")
        if "max_drawdown" in result_block:
            extracted_vars.append("max_drawdown")
        if "total_trades" in result_block:
            extracted_vars.append("total_trades")
        if "trade_num" in result_block:
            extracted_vars.append("trade_num")
        if "final_value" in result_block:
            extracted_vars.append("final_value")
    else:
        extracted_vars = []

    # Step 5: Build new file
    new_lines = []

    # --- Section 1: Header (everything before load_config) ---
    for i in range(0, load_config_range[0]):
        new_lines.append(lines[i])

    # --- Section 2: Replace load_config and resolve_data_path with _shared import ---
    # Remove load_config function + blank lines after it
    # Remove resolve_data_path function + blank lines after it

    # Find where the next function after resolve_data_path starts
    next_func_start = None
    for name, (start, end) in sorted(func_ranges.items(), key=lambda x: x[1][0]):
        if name not in ("load_config", "resolve_data_path", "run"):
            if next_func_start is None or start < next_func_start:
                next_func_start = start
            break

    # Add sys.path and _shared imports
    new_lines.append("")
    new_lines.append("import sys")
    new_lines.append("")
    new_lines.append("# Shared utilities (replaces ~100 lines of boilerplate)")
    new_lines.append("sys.path.insert(0, str(Path(__file__).resolve().parent.parent))")
    new_lines.append(
        "from _shared import load_config, resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report"
    )
    new_lines.append("")

    # --- Section 3: Custom functions (data loading, etc.) ---
    # Everything between resolve_data_path end and run() start
    if next_func_start is not None and run_range is not None:
        # Custom functions are between resolve_data_path end and run() start
        for i in range(next_func_start, run_range[0]):
            new_lines.append(lines[i])

    # --- Section 4: run() function ---
    if run_range is not None:
        run_start, run_end = run_range

        # Find docstring end
        docstring_end = run_start
        if run_start + 1 < len(lines):
            next_line = lines[run_start + 1].strip()
            if next_line.startswith('"""') or next_line.startswith("'''"):
                if next_line.count('"""') >= 2 or next_line.count("'''") >= 2:
                    # Single-line docstring
                    docstring_end = run_start + 1
                else:
                    # Multi-line docstring
                    for j in range(run_start + 2, run_end):
                        if '"""' in lines[j] or "'''" in lines[j]:
                            docstring_end = j
                            break

        # Add function signature + docstring
        for i in range(run_start, docstring_end + 1):
            new_lines.append(lines[i])

        # Body start (after docstring, skipping blank lines)
        body_start = docstring_end + 1
        while body_start < run_end and lines[body_start].strip() == "":
            new_lines.append("")  # preserve blank lines
            body_start += 1

        # Now process the body: keep unique code, replace boilerplate blocks
        # We'll walk through lines and skip/replace known blocks

        i = body_start
        while i < run_end:
            line = lines[i]

            # Skip analyzer block
            if analyzer_start is not None and i == analyzer_start:
                # Replace with add_standard_analyzers call
                if has_sharpe_kwargs:
                    new_lines.append(
                        f'    add_standard_analyzers(cerebro, prefix="{prefix}", add_total_value={add_total_value}, sharpe_kwargs={{"annualize": True, "riskfreerate": 0.0}})'
                    )
                else:
                    new_lines.append(
                        f'    add_standard_analyzers(cerebro, prefix="{prefix}", add_total_value={add_total_value})'
                    )
                i = analyzer_end
                continue

            # Skip TradeLogger block
            if trade_logger_start is not None and i == trade_logger_start:
                new_lines.append("    add_trade_logger(cerebro)")
                i = trade_logger_end
                continue

            # Handle run_line: replace result extraction with run_and_report + unpack
            if run_line is not None and i == run_line:
                # Check if there's a "Starting backtest" print before run_line
                prev_line = lines[i - 1].strip() if i > 0 else ""
                if (
                    'print("Starting backtest' in prev_line
                    or "print('Starting backtest" in prev_line
                    or 'print("Running' in prev_line
                    or "print('Running" in prev_line
                ):
                    # Remove the previous print line from new_lines
                    if new_lines and (
                        "Starting backtest" in new_lines[-1]
                        or "Running" in new_lines[-1]
                        or 'print(f"\\nRunning' in new_lines[-1]
                    ):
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

                # Skip to assertion_start
                i = assertion_start
                continue

            # Keep all other lines (data loading, strategy setup, assertions, etc.)
            new_lines.append(line)
            i += 1

    # --- Section 5: if __name__ block ---
    main_start = None
    for i in range(run_end if run_range else 0, len(lines)):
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
        print(f"Failed: {errors}")


if __name__ == "__main__":
    main()
