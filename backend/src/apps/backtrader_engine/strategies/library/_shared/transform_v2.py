#!/usr/bin/env python
"""V2: Reliable batch transformation using AST + line-level anchors.

Strategy:
1. AST to find load_config/resolve_data_path function boundaries
2. Line-level anchor detection for analyzers, TradeLogger, result blocks
3. Build new file line by line from sections
4. Syntax-verify each output
"""

from __future__ import annotations

import ast
from pathlib import Path

LIB_DIR = Path(__file__).resolve().parent.parent


def find_trade_logger_end(lines: list[str], start_line: int) -> int | None:
    """Find the end line (exclusive) of the TradeLogger block."""
    observer_line = None
    for i in range(start_line, min(start_line + 5, len(lines))):
        if "cerebro.addobserver(" in lines[i]:
            observer_line = i
            break
    if observer_line is None:
        return None

    depth = 0
    for i in range(observer_line, len(lines)):
        line = lines[i]
        depth += line.count("(") - line.count(")")
        if depth == 0 and i > observer_line:
            return i + 1
    return None


def find_analyzer_block(lines: list[str]) -> tuple[int | None, int | None]:
    """Find the start and end (exclusive) of analyzer add lines."""
    start = None
    end = None
    for i, line in enumerate(lines):
        if "# Add analyzers" in line or "# Attach performance analyzers" in line:
            start = i
        if start is not None and i > start:
            if line.strip().startswith("cerebro.addanalyzer"):
                end = i + 1
            elif end is not None and not line.strip().startswith("cerebro.addanalyzer"):
                # We found the end - this is the next line after analyzers
                # But the comment line "# Logging configuration" is also part of the block to remove
                pass
    return start, end


def find_result_block(lines: list[str]) -> tuple[int | None, int | None]:
    """Find the result extraction + printing block (between cerebro.run() and assertions)."""
    run_line = None
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped == "results = cerebro.run()" or stripped == "cerebro.run()":
            run_line = i
            break
        if stripped == "results = cerebro.run(**cerebro_run_kwargs)":
            run_line = i
            break

    if run_line is None:
        return None, None

    # Find assertion start
    assertion_start = None
    for i in range(run_line + 1, len(lines)):
        stripped = lines[i].strip()
        if stripped.startswith("# **Critical**") or stripped.startswith("# Assert"):
            assertion_start = i
            break
        if stripped.startswith("assert ") and assertion_start is None:
            # Make sure this is actually an assertion line (not in a string)
            assertion_start = i
            break

    return run_line, assertion_start


def detect_prefix(content: str) -> str:
    """Detect analyzer name prefix (my_ or empty)."""
    if '_name="my_' in content or "_name='my_" in content:
        return "my_"
    return ""


def detect_rnorm_key(content: str) -> str:
    """Detect rnorm key (rnorm or rnorm100)."""
    if "rnorm100" in content:
        return "rnorm100"
    return "rnorm"


def detect_sharpe_kwargs(content: str) -> bool:
    """Check if SharpeRatio has annualize=True."""
    return "annualize=True" in content


def detect_total_value(content: str) -> bool:
    """Check if TotalValue analyzer is added (not all files have it)."""
    # Check if there's no TotalValue analyzer
    has_total_value = (
        "bt.analyzers.TotalValue" in content
        or '_name="my_value"' in content
        or "_name='my_value'" in content
        or '_name="total_value"' in content
    )
    return has_total_value


def build_imports_block(has_future: bool, has_sharpe_kwargs: bool) -> str:
    """Build the new imports section."""
    lines = []
    lines.append("import sys")
    lines.append("from pathlib import Path")
    lines.append("")
    lines.append("import backtrader as bt")
    lines.append("")
    lines.append("# Shared utilities (eliminates ~100 lines of boilerplate)")
    lines.append("sys.path.insert(0, str(Path(__file__).resolve().parent.parent))")

    imports = ["load_config", "resolve_data_path", "add_standard_analyzers", "add_trade_logger", "run_and_report"]
    lines.append(f"from _shared import {', '.join(imports)}")
    lines.append("")
    lines.append("BASE_DIR = Path(__file__).resolve().parent")

    return "\n".join(lines)


def transform_file(filepath: Path) -> str | None:
    """Transform a single run.py file. Returns new content or None on error."""
    content = filepath.read_text(encoding="utf-8")
    lines = content.split("\n")

    # Step 1: Parse with AST
    try:
        tree = ast.parse(content)
    except SyntaxError as e:
        return f"# SYNTAX ERROR in original: {e}\n{content}"

    func_ranges = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            func_ranges[node.name] = (node.lineno - 1, node.end_lineno)

    # Step 2: Detect characteristics
    has_future = "from __future__" in content
    prefix = detect_prefix(content)
    rnorm_key = detect_rnorm_key(content)
    has_sharpe_kwargs = detect_sharpe_kwargs(content)
    add_total_value = detect_total_value(content)

    # Step 3: Find boilerplate function boundaries
    load_config_range = func_ranges.get("load_config")
    resolve_data_range = func_ranges.get("resolve_data_path")

    # Step 4: Find blocks to replace
    analyzer_start, analyzer_end = find_analyzer_block(lines)
    assertion_start = None  # will be set below

    # Find TradeLogger block
    trade_logger_start = None
    trade_logger_end = None
    for i, line in enumerate(lines):
        if "# Logging configuration" in line:
            trade_logger_start = i
            trade_logger_end = find_trade_logger_end(lines, i)
            break

    # Find result block
    run_line, assertion_start = find_result_block(lines)

    # Step 5: Build new file
    new_lines = []

    # --- Header section (before load_config) ---
    if load_config_range:
        # Everything from line 0 to load_config_range[0]
        header_end = load_config_range[0]
    else:
        header_end = 0

    # Determine where imports end and custom functions begin
    # We need to keep the original imports section up to the first function
    # that is NOT load_config or resolve_data_path
    first_custom_func_line = None
    custom_funcs_start = None
    for name in ["load_config", "resolve_data_path"]:
        if name in func_ranges:
            # These are boilerplate, skip them
            pass
    for name, (start, end) in sorted(func_ranges.items(), key=lambda x: x[1][0]):
        if name not in ("load_config", "resolve_data_path", "run"):
            if first_custom_func_line is None:
                first_custom_func_line = start
            if custom_funcs_start is None:
                custom_funcs_start = start

    # Copy lines from header (0) to before first custom function
    # But skip load_config and resolve_data_path
    skip_ranges = []
    if "load_config" in func_ranges:
        skip_ranges.append(func_ranges["load_config"])
    if "resolve_data_path" in func_ranges:
        skip_ranges.append(func_ranges["resolve_data_path"])

    skip_ranges.sort()

    # Find the end of the header/imports section (before first custom func or before run())
    if custom_funcs_start is not None:
        header_section_end = custom_funcs_start
    elif "run" in func_ranges:
        header_section_end = func_ranges["run"][0]
    else:
        header_section_end = len(lines)

    # Copy everything before the first function, skipping boilerplate
    i = 0
    skip_idx = 0
    while i < header_section_end:
        # Check if we're in a skip range
        if skip_idx < len(skip_ranges) and skip_ranges[skip_idx][0] <= i < skip_ranges[skip_idx][1]:
            # Find the end of this skip range
            i = skip_ranges[skip_idx][1]
            skip_idx += 1
            # Skip blank lines after the function
            while i < len(lines) and lines[i].strip() == "":
                i += 1
            continue

        new_lines.append(lines[i])
        i += 1

    # Add sys.path.insert and _shared imports after the last original import
    # Find the last import line
    last_import_idx = -1
    for idx in range(len(new_lines)):
        line = new_lines[idx]
        if line.startswith("import ") or line.startswith("from "):
            last_import_idx = idx

    # Find BASE_DIR line
    base_dir_idx = None
    for idx in range(len(new_lines)):
        if "BASE_DIR" in new_lines[idx] and "Path" in new_lines[idx]:
            base_dir_idx = idx
            break

    # Insert sys.path and _shared imports after last import
    shared_imports = [
        "",
        "import sys",
        "",
        "# Shared utilities (eliminates ~120 lines of boilerplate)",
        "sys.path.insert(0, str(Path(__file__).resolve().parent.parent))",
    ]

    _shared_imports_list = [
        "load_config",
        "resolve_data_path",
        "add_standard_analyzers",
        "add_trade_logger",
        "run_and_report",
    ]
    shared_imports.append(f"from _shared import {', '.join(_shared_imports_list)}")

    if last_import_idx >= 0:
        insert_at = last_import_idx + 1
        for imp in reversed(shared_imports):
            new_lines.insert(insert_at, imp)
    else:
        # Insert at beginning
        for imp in reversed(shared_imports):
            new_lines.insert(0, imp)

    # Now add custom functions (between header and run())
    # These are data loading functions, etc.
    if custom_funcs_start is not None and "run" in func_ranges:
        run_start = func_ranges["run"][0]
        for i in range(custom_funcs_start, run_start):
            new_lines.append(lines[i])

    # Add blank line before run()
    new_lines.append("")

    # Now add the run() function
    if "run" in func_ranges:
        run_start = func_ranges["run"][0]
        run_end = func_ranges["run"][1]

        # Copy run() function signature and docstring
        # Find the end of docstring (if any)
        docstring_end = run_start
        for i in range(run_start, min(run_start + 10, len(lines))):
            if i == run_start:
                new_lines.append(lines[i])  # def run(...):
            elif i == run_start + 1 and lines[i].strip().startswith('"""') or lines[i].strip().startswith("'''"):
                # Multi-line docstring
                doc_lines = []
                j = i
                while j < len(lines):
                    doc_lines.append(lines[j])
                    if lines[j].strip().endswith('"""') or lines[j].strip().endswith("'''"):
                        if len(doc_lines) > 1 or j > i:
                            break
                    j += 1
                docstring_end = j
                for dl in doc_lines:
                    new_lines.append(dl)
                break
            elif i == run_start + 1 and lines[i].strip().startswith("#"):
                # Comment instead of docstring
                new_lines.append(lines[i])
            else:
                break

        # Add the function body using _shared utilities
        # Find where the run() body starts (after docstring)
        body_start = max(docstring_end + 1, run_start + 1)
        while body_start < len(lines) and lines[body_start].strip() == "":
            body_start += 1

        # Now find the strategy-specific parts to preserve:
        # - config loading
        # - cerebro creation (skip, use create_cerebro)
        # - strategy addition
        # - data loading (preserve)
        # - commission setup (preserve, skip setcash/setcommission)
        # - analyzers (skip, use add_standard_analyzers)
        # - TradeLogger (skip, use add_trade_logger)
        # - cerebro.run() + result extraction + printing (skip, use run_and_report)
        # - assertions (preserve)

        # Strategy: Walk through run() body and categorize each line
        # Lines to keep: data loading, strategy-specific logic, assertions
        # Lines to skip: boilerplate (analyzers, tradelogger, result extraction)

        in_run_body = False
        run_body_lines = []

        for i in range(body_start, run_end):
            line = lines[i]
            stripped = line.strip()

            # Skip analyzer lines
            if analyzer_start is not None and analyzer_start <= i < (analyzer_end or 0):
                continue
            # Skip TradeLogger lines
            if (
                trade_logger_start is not None
                and trade_logger_end is not None
                and trade_logger_start <= i < trade_logger_end
            ):
                continue
            # Skip result extraction + printing lines (between run_line and assertion_start)
            if run_line is not None and assertion_start is not None and run_line <= i < assertion_start:
                continue

            run_body_lines.append(line)

        # Now we need to insert our _shared calls at the right places in run_body_lines
        # Strategy:
        # 1. Replace config = load_config() if needed (but load_config is already from _shared)
        # 2. After strategy is added, insert add_standard_analyzers and add_trade_logger
        # 3. Replace cerebro.run() and result extraction with run_and_report

        # Let's rebuild run() body more carefully

        # Find key positions in run_body_lines
        config_line_idx = None
        cerebro_create_idx = None
        addstrategy_idx = None
        data_end_idx = None  # After data loading, before broker setup
        old_run_idx = None

        for idx, line in enumerate(run_body_lines):
            s = line.strip()
            if "config = load_config()" in s or "config = load_config" in s:
                config_line_idx = idx
            if "bt.Cerebro" in s or "cerebro = bt.Cerebro" in s:
                cerebro_create_idx = idx
            if "addstrategy" in s:
                addstrategy_idx = idx
            if "cerebro.run()" in s or "results = cerebro.run()" in s:
                old_run_idx = idx

        # Find the end of data loading (after adddata/addstrategy, before broker setup)
        # This is tricky - we need to find where data-specific code ends
        # Look for broker setup lines
        broker_setup_start = None
        for idx, line in enumerate(run_body_lines):
            s = line.strip()
            if "setcash" in s or "setcommission" in s or "addcommissioninfo" in s:
                if broker_setup_start is None:
                    broker_setup_start = idx

        # Reconstruct run() body
        final_body = []

        # Config loading line
        if config_line_idx is not None:
            final_body.append(run_body_lines[config_line_idx])

        # Everything from after config to before broker setup is data loading + strategy
        # Keep it all
        data_start = (config_line_idx + 1) if config_line_idx is not None else 0
        data_end = (
            broker_setup_start
            if broker_setup_start is not None
            else (old_run_idx if old_run_idx is not None else len(run_body_lines))
        )

        for i in range(data_start, data_end):
            final_body.append(run_body_lines[i])

        # Add broker setup lines (skip setcash/setcommission since create_cerebro handles them)
        # But keep addcommissioninfo calls
        if broker_setup_start is not None:
            for i in range(broker_setup_start, len(run_body_lines)):
                s = run_body_lines[i].strip()
                if "setcash" in s:
                    continue  # handled by create_cerebro
                if "setcommission" in s and "addcommissioninfo" not in s:
                    continue  # handled by create_cerebro
                if old_run_idx is not None and i >= old_run_idx:
                    break
                final_body.append(run_body_lines[i])

        # Add _shared calls
        final_body.append("")
        final_body.append("    # Add standard analyzers and logger")

        if has_sharpe_kwargs:
            final_body.append(
                f'    add_standard_analyzers(cerebro, prefix="{prefix}", add_total_value={add_total_value}, sharpe_kwargs={{"annualize": True, "riskfreerate": 0.0}})'
            )
        else:
            final_body.append(
                f'    add_standard_analyzers(cerebro, prefix="{prefix}", add_total_value={add_total_value})'
            )

        final_body.append("    add_trade_logger(cerebro)")
        final_body.append("")
        final_body.append("    # Run backtest and report results")
        final_body.append(
            f'    results = run_and_report(cerebro, title="{filepath.parent.name} Backtest Results", prefix="{prefix}", rnorm_key="{rnorm_key}")'
        )
        final_body.append('    strat = results["strat"]')

        # Add assertions (preserved from original)
        if assertion_start is not None:
            # Map assertion variables to results dict keys
            # Original code uses local variables like sharpe_ratio, annual_return, etc.
            # New code uses results dict
            for i in range(assertion_start, run_end):
                orig_line = lines[i]
                # Replace local variable references with results dict access
                new_line = orig_line
                for var_name in [
                    "sharpe_ratio",
                    "annual_return",
                    "max_drawdown",
                    "total_trades",
                    "final_value",
                    "bar_num",
                ]:
                    if var_name in new_line:
                        new_line = new_line.replace(var_name, f'results["{var_name}"]')
                final_body.append(new_line)

        # Add return statement
        final_body.append("")
        final_body.append('    print("\\nAll tests passed!")')
        final_body.append("    return results")

        # Now add the run() body lines
        indent = "    "
        for line in final_body:
            if line.strip():
                new_lines.append(line)
            else:
                new_lines.append("")

    # Add main block
    if "main_start" in func_ranges:
        pass  # TODO

    # Find if __name__ block
    main_start = None
    for i in range(len(lines)):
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
    # Exclude _shared and the 3 already-transformed samples
    exclude = {"_shared", "002_dual_ma", "019_arbitrage", "043_signals"}
    files = [f for f in files if f.parent.name not in exclude]

    print(f"Found {len(files)} files to transform")

    errors = []
    success = 0

    for fp in files:
        dirname = fp.parent.name
        print(f"  Processing {dirname}...", end=" ")

        try:
            new_content = transform_file(fp)
            if new_content is None:
                print("SKIP (no transform)")
                continue

            if new_content.startswith("# SYNTAX ERROR"):
                print("SKIP (original has syntax error)")
                errors.append(dirname)
                continue

            # Syntax check
            try:
                ast.parse(new_content)
            except SyntaxError as e:
                print(f"FAIL (syntax error: {e})")
                errors.append(dirname)
                continue

            # Write back
            fp.write_text(new_content, encoding="utf-8")
            print("OK")
            success += 1

        except Exception as e:
            print(f"FAIL ({e})")
            errors.append(dirname)

    print(f"\nResults: {success} succeeded, {len(errors)} failed")
    if errors:
        print(f"Failed: {errors}")


if __name__ == "__main__":
    main()
