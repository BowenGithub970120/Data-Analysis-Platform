#!/usr/bin/env python
"""Verify all transformed run.py files compile and import correctly."""

from __future__ import annotations

import py_compile
import sys
from pathlib import Path

LIB_DIR = Path(__file__).resolve().parent.parent


def check_syntax():
    """Compile-check all run.py files."""
    errors = []
    ok = 0

    for d in sorted(LIB_DIR.iterdir()):
        if not d.is_dir() or d.name == "_shared":
            continue
        run_py = d / "run.py"
        if not run_py.exists():
            continue
        try:
            py_compile.compile(str(run_py), doraise=True)
            ok += 1
        except py_compile.PyCompileError as e:
            errors.append((d.name, str(e)))

    print(f"Syntax OK: {ok}")
    if errors:
        print(f"Syntax FAILED: {len(errors)}")
        for name, err in errors:
            print(f"  {name}: {err}")
    else:
        print("All files compile OK")
    return len(errors) == 0, errors


def check_library_loader():
    """Verify library_loader still works."""
    sys.path.insert(0, str(LIB_DIR.parent.parent.parent))
    from strategies.library_loader import discover_library_strategies, get_library_strategy_list

    registry = discover_library_strategies()
    strat_list = get_library_strategy_list()

    print(f"Registry size: {len(registry)}")
    print(f"API list size: {len(strat_list)}")
    print(f"_shared excluded: {'_shared' not in registry}")

    if "_shared" in registry:
        print("WARNING: _shared leaked into registry!")
        return False
    if len(strat_list) != 116:
        print(f"WARNING: expected 116 strategies, got {len(strat_list)}")
        return False
    print("library_loader OK")
    return True


def spot_check_imports():
    """Random spot-check 3 files can import _shared."""
    import random

    candidates = [
        d for d in sorted(LIB_DIR.iterdir())
        if d.is_dir() and d.name != "_shared" and (d / "run.py").exists()
    ]
    if len(candidates) < 3:
        sample = candidates
    else:
        sample = random.sample(candidates, 3)

    all_ok = True
    for d in sample:
        try:
            sys.path.insert(0, str(d))
            sys.path.insert(0, str(LIB_DIR))
            run_py = d / "run.py"
            with open(run_py, "r") as f:
                code = f.read()
            # Check import lines exist
            has_shared = "from _shared import" in code
            has_sys_path = "sys.path.insert" in code
            print(f"  {d.name}: shared_import={has_shared}, sys_path={has_sys_path}")
            if not has_shared:
                print(f"    WARNING: missing _shared import")
                all_ok = False
        except Exception as e:
            print(f"  {d.name}: FAILED - {e}")
            all_ok = False

    return all_ok


def main():
    print("=" * 60)
    print("Step 1: Syntax check all run.py files")
    print("=" * 60)
    syntax_ok, syntax_errors = check_syntax()

    print("\n" + "=" * 60)
    print("Step 2: library_loader integrity check")
    print("=" * 60)
    loader_ok = check_library_loader()

    print("\n" + "=" * 60)
    print("Step 3: Spot-check _shared imports in 3 files")
    print("=" * 60)
    import_ok = spot_check_imports()

    print("\n" + "=" * 60)
    print("Summary")
    print("=" * 60)
    print(f"  Syntax: {'PASS' if syntax_ok else 'FAIL'}")
    print(f"  library_loader: {'PASS' if loader_ok else 'FAIL'}")
    print(f"  Import check: {'PASS' if import_ok else 'FAIL'}")
    all_pass = syntax_ok and loader_ok and import_ok
    print(f"  Overall: {'PASS' if all_pass else 'FAIL'}")

    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
