"""
批量修复 backend/ 中所有 `except Exception:` (无 as) → `except Exception as e:`
每个修复文件会先备份到 C:/Users/Scarcity/Desktop/db_backup_2026-07-21/code_fix_except/

策略：
1. `except Exception:` → `except Exception as e:` + 在 except 块首行插入 `logger.exception("...")`
2. 如果文件已有 logger 导入，使用已有 logger；否则添加 `import logging; logger = logging.getLogger(__name__)`
"""
import os
import re
import shutil
from pathlib import Path
from datetime import datetime

BACKEND_ROOT = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\backend")
BACKUP_ROOT = Path(r"C:\Users\Scarcity\Desktop\db_backup_2026-07-21\code_fix_except")

EXCLUDE_DIRS = {"library", "alembic", "__pycache__", ".cleanup-backup"}
EXCLUDE_FILES = {"fix_except_no_as.py"}

stats = {"files_modified": 0, "fixes_applied": 0, "errors": []}

LOGGER_IMPORT = "import logging"
LOGGER_DEF = "logger = logging.getLogger(__name__)"


def has_logger(content: str) -> bool:
    """Check if file already has a logger defined."""
    return bool(re.search(r'^\s*logger\s*=\s*logging\.getLogger', content, re.MULTILINE))


def add_logger_if_missing(lines: list[str]) -> list[str]:
    """Add logger import and definition if missing."""
    content = "".join(lines)
    if has_logger(content):
        return lines

    # Find the last complete import line (skip multi-line imports ending with '(')
    last_import_idx = -1
    for i, line in enumerate(lines):
        stripped = line.strip()
        if re.match(r'^(import |from )', stripped) and not stripped.endswith('('):
            last_import_idx = i

    if last_import_idx >= 0:
        # Insert after last import
        lines.insert(last_import_idx + 1, f"\n{LOGGER_IMPORT}\n{LOGGER_DEF}\n")
    else:
        # Insert at top
        lines.insert(0, f"{LOGGER_IMPORT}\n{LOGGER_DEF}\n\n")

    return lines


def fix_except_no_as(content: str, filepath: Path) -> tuple[str, int]:
    """Fix `except Exception:` (bare, no 'as') → `except Exception as e:` + logger."""
    fixes = 0

    # Pattern: `except Exception:` (NOT followed by 'as' or 'Exception as')
    # Must handle indentation
    pattern = re.compile(r'^(\s*)except\s+Exception\s*:\s*(#.*)?$', re.MULTILINE)

    def replacer(match):
        nonlocal fixes
        indent = match.group(1)
        comment = match.group(2) or ""

        # Build replacement
        replacement = f'{indent}except Exception as e:{comment}\n'
        # Add logger.exception with context from surrounding code
        replacement += f'{indent}    logger.exception("Unexpected error in {filepath.stem}")\n'
        fixes += 1
        return replacement

    new_content = pattern.sub(replacer, content)

    # Double check: make sure we didn't already have `as e` somewhere
    # This pattern catches `except Exception as e:` which we DON'T want to double-fix
    # Our pattern above only matches `except Exception:` without `as`, so it's safe

    return new_content, fixes


def process_file(filepath: Path):
    """Process a single Python file."""
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()

        # Check if file has bare except Exception:
        if not re.search(r'^(\s*)except\s+Exception\s*:', content, re.MULTILINE):
            return  # No bare except Exception found

        # Fix bare except Exception:
        new_content, fixes = fix_except_no_as(content, filepath)
        if fixes == 0:
            return

        # Add logger if missing
        lines = new_content.splitlines(keepends=True)
        lines = add_logger_if_missing(lines)
        new_content = "".join(lines)

        # Backup
        rel_path = filepath.relative_to(BACKEND_ROOT)
        backup_path = BACKUP_ROOT / rel_path
        backup_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(filepath, backup_path)

        # Write fix
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(new_content)

        stats["files_modified"] += 1
        stats["fixes_applied"] += fixes
        print(f"  [OK] {rel_path}: {fixes} fixes")

    except Exception as e:
        stats["errors"].append(f"{filepath}: {e}")
        print(f"  [ERR] {filepath}: {e}")


def main():
    print("=" * 60)
    print("批量修复 except Exception: (无 as)")
    print(f"时间: {datetime.now().isoformat()}")
    print("=" * 60)

    # Walk all Python files
    for pyfile in BACKEND_ROOT.rglob("*.py"):
        # Skip excluded dirs
        parts = set(pyfile.relative_to(BACKEND_ROOT).parts)
        if parts & EXCLUDE_DIRS:
            continue
        if pyfile.name in EXCLUDE_FILES:
            continue

        process_file(pyfile)

    # Summary
    print("\n" + "=" * 60)
    print(f"修复完成:")
    print(f"  修改文件数: {stats['files_modified']}")
    print(f"  应用修复数: {stats['fixes_applied']}")
    print(f"  错误数:     {len(stats['errors'])}")
    print(f"  备份位置:   {BACKUP_ROOT}")
    if stats["errors"]:
        print("\n错误详情:")
        for err in stats["errors"]:
            print(f"  - {err}")
    print("=" * 60)


if __name__ == "__main__":
    main()
