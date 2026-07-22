"""
批量修复 backend/ 核心业务代码中的 print() → logger 调用 (v2)
使用逐行解析，处理多行 print 和 f-string。
"""
import re
import shutil
from pathlib import Path
from datetime import datetime

BACKEND_ROOT = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\backend")
BACKUP_ROOT = Path(r"C:\Users\Scarcity\Desktop\db_backup_2026-07-21\code_fix_print")

LOGGER_IMPORT_LINE = "import logging\n"
LOGGER_DEF_LINE = "logger = logging.getLogger(__name__)\n"

# Core business files with print
TARGET_FILES = [
    "core/events/__init__.py",
    "core/events/event_bus.py",
    "src/shared/events/domain_events.py",
    "backtrader_engine/strategies/base.py",
    "backtrader_engine/strategies/grid_strategy.py",
    "easyxt_core/easy_xt/data_api.py",
    "easyxt_core/easy_xt/data_reader.py",
    "easyxt_core/easy_xt/config.py",
    "easyxt_core/easy_xt/load_config.py",
    "easyxt_core/worldquant_operators.py",
    "easyxt_core/neutralization.py",
    "src/apps/crawler/infrastructure/wechat_price_crawler.py",
    "src/apps/macro_analysis/infrastructure/cpi_engine/evaluator.py",
    "src/apps/macro_analysis/domain/cpi_forecast_engine.py",
    "src/apps/macro_analysis/infrastructure/cpi_engine/granger.py",
    "crawlers/mooket_login.py",
    "crawlers/niuxiaohao/crawler.py",
    "crawlers/mooket_crawler.py",
    "crawlers/scheduler.py",
    "db/timescaledb_setup.py",
    "db/migrate_to_pg.py",
    "factors/migrate_db_factors.py",
    "modules/work_nodes/ml_gru_node.py",
    "modules/work_nodes/ml_lstm_node.py",
    "modules/work_nodes/mtl_factor_build_node.py",
    "modules/work_nodes/mtl_nn_node.py",
    "src/apps/crawler/cattle_global/infrastructure/db/bootstrap_missing_data.py",
    "src/apps/crawler/cattle_global/infrastructure/services/cost_benefit_parser.py",
    "src/apps/crawler/cattle_global/infrastructure/db/fix_cattle_labels.py",
    "beef_crawler/schedulers/article_scheduler.py",
    "beef_crawler/scrapy_spiders/beef_project/spiders/cifer_query.py",
    "beef_crawler/cli.py",
]

stats = {"files_modified": 0, "fixes_applied": 0, "errors": []}


def has_logger(lines):
    for line in lines:
        if "logger = logging.getLogger" in line:
            return True
    return False


def add_logger(lines):
    if has_logger(lines):
        return lines
    # Find last import
    last_import = -1
    for i, line in enumerate(lines):
        if line.startswith("import ") or line.startswith("from "):
            last_import = i
    if last_import >= 0:
        lines.insert(last_import + 1, LOGGER_IMPORT_LINE)
        lines.insert(last_import + 2, LOGGER_DEF_LINE)
    else:
        lines.insert(0, LOGGER_DEF_LINE)
        lines.insert(0, LOGGER_IMPORT_LINE)
    return lines


def classify_log_level(inner_text):
    """Heuristic: look at print content to determine log level."""
    t = inner_text.strip()
    # Error indicators
    if any(kw in t for kw in ["[ERROR]", "[FAIL]", "[ERR]", "失败", "错误", "异常", "Error", "FAIL"]):
        return "error"
    # Warning
    if any(kw in t for kw in ["[WARN]", "[WARNING]", "警告", "WARN", "Warning"]):
        return "warning"
    # Debug
    if any(kw in t for kw in ["[DEBUG]", "调试"]):
        return "debug"
    return "info"


def replace_print_in_content(content):
    """
    Line-by-line replacement. Handles simple print() calls.
    For multi-line, we use a state machine approach.
    """
    lines = content.split("\n")
    result = []
    fixes = 0
    in_multiline_print = False
    multiline_buffer = []
    multiline_indent = ""

    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # Skip lines that are docstring examples
        if stripped.startswith(">>> print(") or stripped.startswith("... "):
            result.append(line)
            i += 1
            continue

        # Skip print in string literals or comments
        if '"""' in stripped or "'''" in stripped or stripped.startswith("#"):
            result.append(line)
            i += 1
            continue

        # Detect print( start
        match = re.match(r'^(\s*)print\((.*)', stripped)
        if match and not in_multiline_print:
            indent = match.group(1)
            after_print = match.group(2)

            # Check if this print is complete (closing paren at same line)
            # Simple heuristic: count parens
            open_count = after_print.count("(") - after_print.count(")")
            if open_count <= 0 and after_print.rstrip().endswith(")"):
                # Single-line print: print(xxx)
                # Extract content between print( and the final )
                inner = after_print
                # Remove trailing )
                if inner.endswith(")"):
                    inner = inner[:-1]
                level = classify_log_level(inner)
                result.append(f'{indent}logger.{level}({inner})')
                fixes += 1
            else:
                # Start of multi-line print
                in_multiline_print = True
                multiline_buffer = [after_print]
                multiline_indent = indent
        elif in_multiline_print:
            # Continue collecting multi-line print
            # Check if this line closes the print
            if stripped.endswith(")"):
                multiline_buffer.append(stripped)
                # Reconstruct and replace
                full_inner = "\n".join(multiline_buffer)
                # Remove trailing )
                if full_inner.endswith(")"):
                    full_inner = full_inner[:-1]
                level = classify_log_level(full_inner)
                result.append(f'{multiline_indent}logger.{level}({full_inner})')
                fixes += 1
                in_multiline_print = False
                multiline_buffer = []
            else:
                multiline_buffer.append(stripped)
        else:
            result.append(line)

        i += 1

    return "\n".join(result), fixes


def process_file(filepath):
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()

        # Quick check: any print() calls?
        if "print(" not in content:
            return

        new_content, fixes = replace_print_in_content(content)
        if fixes == 0:
            return

        # Add logger if needed
        lines = new_content.split("\n")
        lines = add_logger(lines)
        new_content = "\n".join(lines)

        # Backup
        rel_path = filepath.relative_to(BACKEND_ROOT)
        backup_path = BACKUP_ROOT / rel_path
        backup_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(filepath, backup_path)

        # Write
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
    print("批量修复 print() → logger 调用 (v2)")
    print(f"时间: {datetime.now().isoformat()}")
    print("=" * 60)

    for rel in TARGET_FILES:
        filepath = BACKEND_ROOT / rel
        if filepath.exists():
            process_file(filepath)
        else:
            print(f"  [SKIP] {rel} (not found)")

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
