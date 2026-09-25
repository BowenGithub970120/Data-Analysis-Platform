"""
批量修复 backend/ 核心业务代码中的 print() → logger 调用。

策略：
- 只处理核心业务代码，跳过一次性脚本和诊断脚本
- 已有 logger → 替换 print() 为 logger.info/warning/error
- 无 logger → 添加 logging import + logger 定义，然后替换
- 保留 [OK]/[WARN]/[ERROR] 等前缀语义映射到正确的日志级别
"""

import re
import shutil
from datetime import datetime
from pathlib import Path

BACKEND_ROOT = Path(r"C:\Users\Scarcity\Desktop\Data-analysis\backend")
BACKUP_ROOT = Path(r"C:\Users\Scarcity\Desktop\db_backup_2026-07-21\code_fix_print")

EXCLUDE_DIRS = {"library", "alembic", "__pycache__", ".cleanup-backup", "scripts", "tests"}
EXCLUDE_FILES = {"fix_except_no_as.py", "fix_print.py"}

LOGGER_IMPORT = "import logging"
LOGGER_DEF = "logger = logging.getLogger(__name__)"

# Files to process (core business code with print)
TARGET_FILES = {
    # Category A: core business code, NO LOGGER
    "src/shared/events/domain_events.py",
    "core/events/__init__.py",
    "backtrader_engine/strategies/base.py",
    "backtrader_engine/strategies/grid_strategy.py",
    "easyxt_core/easy_xt/data_api.py",
    "easyxt_core/easy_xt/data_reader.py",
    "easyxt_core/easy_xt/config.py",
    "easyxt_core/easy_xt/load_config.py",
    "src/apps/crawler/infrastructure/wechat_price_crawler.py",
    "src/apps/macro_analysis/infrastructure/cpi_engine/evaluator.py",
    "easyxt_core/worldquant_operators.py",
    # Category B: has logger but uses print
    "crawlers/mooket_login.py",
    "crawlers/niuxiaohao/crawler.py",
    "crawlers/mooket_crawler.py",
    "crawlers/scheduler.py",
    "core/events/event_bus.py",
    # 注：db/timescaledb_setup.py 与 db/migrate_to_pg.py 已于 2026-09-25 删除（ADR-034 已否决 PG/TimescaleDB）
    "src/apps/macro_analysis/domain/cpi_forecast_engine.py",
    "src/apps/macro_analysis/infrastructure/cpi_engine/granger.py",
    "easyxt_core/neutralization.py",
    "factors/migrate_db_factors.py",
    "modules/work_nodes/ml_gru_node.py",
    "modules/work_nodes/ml_lstm_node.py",
    "modules/work_nodes/mtl_factor_build_node.py",
    "modules/work_nodes/mtl_nn_node.py",
    "src/apps/crawler/cattle_global/infrastructure/db/bootstrap_missing_data.py",
    "src/apps/crawler/cattle_global/infrastructure/services/cost_benefit_parser.py",
    "beef_crawler/schedulers/article_scheduler.py",
    "beef_crawler/scrapy_spiders/beef_project/spiders/cifer_query.py",
    "beef_crawler/cli.py",
    "src/apps/crawler/cattle_global/infrastructure/db/fix_cattle_labels.py",
}

stats = {"files_modified": 0, "fixes_applied": 0, "errors": []}


def has_logger(content: str) -> bool:
    return bool(re.search(r"^\s*logger\s*=\s*logging\.getLogger", content, re.MULTILINE))


def add_logger_if_missing(lines: list[str]) -> list[str]:
    content = "".join(lines)
    if has_logger(content):
        return lines

    last_import_idx = -1
    for i, line in enumerate(lines):
        if re.match(r"^(import |from )", line):
            last_import_idx = i

    if last_import_idx >= 0:
        lines.insert(last_import_idx + 1, f"\n{LOGGER_IMPORT}\n{LOGGER_DEF}\n")
    else:
        lines.insert(0, f"{LOGGER_IMPORT}\n{LOGGER_DEF}\n\n")

    return lines


def map_print_to_logger(line: str) -> tuple[str, str]:
    """
    Map print() content to appropriate logger level.
    Returns (level, format_string)
    """
    # Extract the content inside print()
    content = line.strip()

    # Map based on prefix patterns
    content.lower()

    # Error patterns
    if any(kw in content for kw in ["[ERROR]", "[FAIL]", "[ERR]", "失败", "错误", "异常"]):
        return "error", content
    # Warning patterns
    if any(kw in content for kw in ["[WARN]", "[WARNING]", "警告"]):
        return "warning", content
    # Debug patterns
    if any(kw in content for kw in ["[DEBUG]", "调试"]):
        return "debug", content
    # Info patterns
    if any(kw in content for kw in ["[OK]", "[INFO]", "成功", "完成", "开始"]):
        return "info", content
    # Default
    return "info", content


def fix_print_in_file(content: str, filepath: Path) -> tuple[str, int]:
    """Replace print() with logger calls."""
    fixes = 0
    lines = content.splitlines(keepends=True)
    new_lines = []

    # Pattern to match print(...) calls
    print_pattern = re.compile(r"^(\s*)print\((.*)\)\s*$")

    for line in lines:
        match = print_pattern.match(line)
        if match:
            indent = match.group(1)
            inner = match.group(2)

            # Skip docstrings and strings
            if '"""' in inner or "'''" in inner or '"' in inner.split("#")[0].strip().startswith('"'):
                new_lines.append(line)
                continue

            # Determine log level
            level, _ = map_print_to_logger(inner)
            new_lines.append(f"{indent}logger.{level}({inner})\n")
            fixes += 1
        else:
            new_lines.append(line)

    return "".join(new_lines), fixes


def process_file(filepath: Path):
    try:
        with open(filepath, encoding="utf-8") as f:
            content = f.read()

        # Check if file has print statements (skip docstring prints)
        if not re.search(r"^\s*print\(", content, re.MULTILINE):
            return

        new_content, fixes = fix_print_in_file(content, filepath)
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
    print("批量修复 print() → logger 调用")
    print(f"时间: {datetime.now().isoformat()}")
    print("=" * 60)

    for rel in TARGET_FILES:
        filepath = BACKEND_ROOT / rel
        if filepath.exists():
            process_file(filepath)
        else:
            print(f"  [SKIP] {rel} (not found)")

    print("\n" + "=" * 60)
    print("修复完成:")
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
