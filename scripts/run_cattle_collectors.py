"""Run cattle_global external collectors, writing directly to project data dir."""

import importlib.util
import os
import sys

# Add external scripts to path
EXT_SRC = r"C:\Users\Scarcity\Desktop\cattle_global\src"
sys.path.insert(0, EXT_SRC)

PROJ_DB = r"C:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global"
os.makedirs(PROJ_DB, exist_ok=True)

# Patch CattleDB to write to project data dir
import common.db as cdb

_orig_init = cdb.CattleDB.__init__


def _patched_init(self, path):
    fname = os.path.basename(path)
    new_path = os.path.join(PROJ_DB, fname)
    print(f"[CattleDB redirect] {path} -> {new_path}")
    _orig_init(self, new_path)


cdb.CattleDB.__init__ = _patched_init


# Run a script by its module path
def run_script(module_path):
    print(f"\n{'=' * 60}")
    print(f"Running: {module_path}")
    print(f"{'=' * 60}")
    full_path = os.path.join(EXT_SRC, module_path)
    try:
        spec = importlib.util.spec_from_file_location(module_path.replace("/", "_").replace(".py", ""), full_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        # Try calling main() if it exists
        if hasattr(mod, "main"):
            mod.main()
        print(f"[OK] {module_path}")
    except Exception as e:
        print(f"[FAIL] {module_path}: {e}")
        import traceback

        traceback.print_exc()


if __name__ == "__main__":
    scripts = (
        sys.argv[1:]
        if len(sys.argv) > 1
        else [
            "australia/fetch_cattle.py",
            "usa/import_csv.py",
            "usa/import_dairy_nass.py",
            "usa/import_remaining.py",
        ]
    )
    for s in scripts:
        run_script(s)
    print("\n=== All done ===")
