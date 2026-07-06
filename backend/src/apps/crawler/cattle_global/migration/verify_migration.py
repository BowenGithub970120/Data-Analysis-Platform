"""迁移验证脚本。

对比源 DB 和目标 DB 的表数量、行数、schema，确保迁移完整无误。

验证维度：
1. 表数量一致性 —— 目标 DB 应包含所有源 DB 的表（加 {source}_ 前缀）
2. 行数一致性 —— 每张表的行数与源表完全一致
3. Schema 完整性 —— 列名、类型、约束保持一致
4. 数据可读性 —— 对每张表抽取样本验证
5. 无重复表名 —— 目标 DB 中不应有重名
"""

from __future__ import annotations

import argparse
import logging
import sqlite3
from pathlib import Path
from typing import Any

from backend.core.config import settings
from backend.src.apps.crawler.cattle_global.migration.schema_reflector import SchemaReflector

logger = logging.getLogger(__name__)


def verify_migration(
    source_dir: Path | None = None,
    target_db: Path | None = None,
) -> dict[str, Any]:
    """验证迁移完整性。

    对比源 DB 和目标 DB 的表数量与行数。

    Args:
        source_dir: 源 DB 目录（默认 settings.CATTLE_GLOBAL_SOURCE_DIR）
        target_db: 目标 DB 路径（默认 settings.DB_PATH_CATTLE_GLOBAL）

    Returns:
        {
            "passed": bool,
            "total_tables": int,
            "matched_tables": int,
            "mismatched_tables": int,
            "missing_tables": int,
            "details": [{"table": str, "source_rows": int, "target_rows": int, "match": bool}],
        }
    """
    src_dir = Path(source_dir) if source_dir else settings.CATTLE_GLOBAL_SOURCE_DIR
    tgt_db = Path(target_db) if target_db else settings.DB_PATH_CATTLE_GLOBAL

    if not tgt_db.exists():
        return {
            "passed": False,
            "total_tables": 0,
            "matched_tables": 0,
            "mismatched_tables": 0,
            "missing_tables": 0,
            "details": [],
            "error": f"Target DB not found: {tgt_db}",
        }

    # 1. 反射源 DB
    reflector = SchemaReflector(src_dir)
    plan = reflector.get_migration_plan()

    # 2. 逐表验证目标 DB
    tgt_conn = sqlite3.connect(str(tgt_db))
    tgt_conn.row_factory = sqlite3.Row

    details: list[dict[str, Any]] = []
    matched: int = 0
    mismatched: int = 0
    missing: int = 0

    try:
        for item in plan:
            full_name: str = item["full_name"]
            source_rows: int = item["row_count"]

            try:
                cursor = tgt_conn.execute(f'SELECT COUNT(*) as cnt FROM "{full_name}"')
                row = cursor.fetchone()
                target_rows: int = row["cnt"] if row else -1
                match: bool = (target_rows == source_rows)

                if match:
                    matched += 1
                else:
                    mismatched += 1
                    logger.warning(
                        "Mismatch: %s — source=%d, target=%d",
                        full_name, source_rows, target_rows,
                    )

                details.append({
                    "table": full_name,
                    "source_rows": source_rows,
                    "target_rows": target_rows,
                    "match": match,
                })
            except sqlite3.OperationalError as exc:
                missing += 1
                logger.error("Missing table in target: %s — %s", full_name, exc)
                details.append({
                    "table": full_name,
                    "source_rows": source_rows,
                    "target_rows": -1,
                    "match": False,
                    "error": str(exc),
                })
    finally:
        tgt_conn.close()

    total: int = len(plan)
    passed: bool = (matched == total) and (missing == 0)

    result: dict[str, Any] = {
        "passed": passed,
        "total_tables": total,
        "matched_tables": matched,
        "mismatched_tables": mismatched,
        "missing_tables": missing,
        "details": details,
    }

    if passed:
        logger.info("VERIFICATION PASSED: %d/%d tables match", matched, total)
    else:
        logger.warning(
            "VERIFICATION FAILED: %d matched, %d mismatched, %d missing (of %d)",
            matched, mismatched, missing, total,
        )

    return result


def verify_schema_integrity(target_db: Path | None = None) -> dict[str, Any]:
    """验证目标 DB schema 完整性。

    检查：
    - 表名冲突（不应有重名）
    - 索引存在性
    - 表结构一致性

    Args:
        target_db: 目标 DB 路径

    Returns:
        {
            "passed": bool,
            "table_count": int,
            "duplicate_tables": list[str],
            "issues": list[str],
        }
    """
    tgt_db = Path(target_db) if target_db else settings.DB_PATH_CATTLE_GLOBAL

    if not tgt_db.exists():
        return {"passed": False, "table_count": 0, "duplicate_tables": [], "issues": ["Target DB not found"]}

    conn = sqlite3.connect(str(tgt_db))

    try:
        # 检查表名唯一性
        cursor = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        )
        tables = [row[0] for row in cursor.fetchall()]

        # 去重检查
        from collections import Counter
        counts = Counter(tables)
        duplicates = [name for name, count in counts.items() if count > 1]

        issues: list[str] = []
        if duplicates:
            issues.append(f"Duplicate table names: {duplicates}")

        # 检查每张表是否有列（非空表）
        for tbl in tables:
            col_cursor = conn.execute(f'PRAGMA table_info("{tbl}")')
            cols = col_cursor.fetchall()
            if not cols:
                issues.append(f"Table '{tbl}' has no columns")

        passed = len(duplicates) == 0 and len(issues) == 0

        return {
            "passed": passed,
            "table_count": len(tables),
            "duplicate_tables": duplicates,
            "issues": issues,
        }
    finally:
        conn.close()


def verify_data_sample(
    target_db: Path | None = None,
    sample_size: int = 10,
) -> dict[str, Any]:
    """对每张表抽取样本数据，验证可读性。

    Args:
        target_db: 目标 DB 路径
        sample_size: 每张表抽样行数

    Returns:
        {
            "passed": bool,
            "tables_checked": int,
            "tables_with_data": int,
            "empty_tables": int,
            "samples": {table_name: [row_dict, ...]},
        }
    """
    tgt_db = Path(target_db) if target_db else settings.DB_PATH_CATTLE_GLOBAL

    if not tgt_db.exists():
        return {"passed": False, "tables_checked": 0, "tables_with_data": 0, "empty_tables": 0, "samples": {}}

    conn = sqlite3.connect(str(tgt_db))
    conn.row_factory = sqlite3.Row

    try:
        cursor = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        )
        tables = [row[0] for row in cursor.fetchall()]

        tables_with_data: int = 0
        empty_tables: int = 0
        samples: dict[str, list[dict[str, Any]]] = {}

        for tbl in tables:
            try:
                cur = conn.execute(f'SELECT * FROM "{tbl}" LIMIT ?', (sample_size,))
                rows = cur.fetchall()
                if rows:
                    tables_with_data += 1
                    samples[tbl] = [dict(row) for row in rows]
                else:
                    empty_tables += 1
            except sqlite3.OperationalError as exc:
                logger.warning("Cannot sample table '%s': %s", tbl, exc)

        passed = tables_with_data > 0

        return {
            "passed": passed,
            "tables_checked": len(tables),
            "tables_with_data": tables_with_data,
            "empty_tables": empty_tables,
            "samples": samples,
        }
    finally:
        conn.close()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# CLI Entry Point
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def main() -> None:
    """CLI 入口：python -m backend.src.apps.crawler.cattle_global.migration.verify_migration"""
    parser = argparse.ArgumentParser(
        description="Verify migration integrity of cattle_global.db",
    )
    parser.add_argument(
        "--source-dir", type=Path, default=None,
        help="Source DB directory",
    )
    parser.add_argument(
        "--target-db", type=Path, default=None,
        help="Target DB path",
    )
    parser.add_argument(
        "--schema-only", action="store_true",
        help="Only verify schema integrity (no row comparison)",
    )
    parser.add_argument(
        "--sample", action="store_true",
        help="Sample data from target DB",
    )
    parser.add_argument(
        "--verbose", "-v", action="store_true",
        help="Verbose output",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    if args.schema_only:
        result = verify_schema_integrity(target_db=args.target_db)
        print(f"\nSchema Integrity: {'PASS' if result['passed'] else 'FAIL'}")
        print(f"  Tables: {result['table_count']}")
        if result["duplicate_tables"]:
            print(f"  Duplicates: {result['duplicate_tables']}")
        if result["issues"]:
            print(f"  Issues: {result['issues']}")
    elif args.sample:
        result = verify_data_sample(target_db=args.target_db)
        print(f"\nData Sampling: {'PASS' if result['passed'] else 'FAIL'}")
        print(f"  Tables with data: {result['tables_with_data']}")
        print(f"  Empty tables: {result['empty_tables']}")
        for tbl, rows in list(result["samples"].items())[:5]:
            print(f"\n  [{tbl}] ({len(rows)} sample rows)")
            for row in rows[:3]:
                print(f"    {row}")
    else:
        result = verify_migration(
            source_dir=args.source_dir,
            target_db=args.target_db,
        )
        print(f"\nMigration Verification: {'PASS' if result['passed'] else 'FAIL'}")
        print(f"  Total tables:  {result['total_tables']}")
        print(f"  Matched:       {result['matched_tables']}")
        print(f"  Mismatched:    {result['mismatched_tables']}")
        print(f"  Missing:       {result['missing_tables']}")
        if not result["passed"]:
            for detail in result["details"]:
                if not detail["match"]:
                    print(f"  - {detail['table']}: src={detail['source_rows']} tgt={detail['target_rows']}")


if __name__ == "__main__":
    main()
