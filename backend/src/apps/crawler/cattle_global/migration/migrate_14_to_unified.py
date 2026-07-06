"""14 → 1 数据库迁移脚本。

将 14 个独立 SQLite 源 DB 的全部数据无损迁移到 cattle_global.db。

策略：
- 使用 SQLite ATTACH DATABASE 将源 DB 挂载到目标连接
- INSERT INTO target.{source}_{table} SELECT * FROM source.{table} 逐表迁移
- 表名自动添加 {source}_ 前缀
- 支持 --dry-run 模式只分析不执行
- 错误记录但不中断整体流程
"""

from __future__ import annotations

import argparse
import logging
import sqlite3
import time
from pathlib import Path

from backend.core.config import settings
from backend.src.apps.crawler.cattle_global.migration.schema_reflector import SchemaReflector

logger = logging.getLogger(__name__)


def migrate_all(
    source_dir: Path | None = None,
    target_db: Path | None = None,
    dry_run: bool = False,
) -> dict:
    """迁移全部 14 个源 DB → cattle_global.db。

    步骤：
    1. 使用 SchemaReflector 分析所有源 DB
    2. 对每个源 DB：
       a. 连接到目标 DB
       b. ATTACH 源 DB
       c. 逐表 CREATE TABLE ... AS SELECT ... 或 INSERT INTO ... SELECT
       d. DETACH 源 DB
    3. 创建 crawl_checkpoint 元数据表
    4. 返回迁移统计

    Args:
        source_dir: 源 DB 目录（默认 settings.CATTLE_GLOBAL_SOURCE_DIR）
        target_db: 目标 DB 路径（默认 settings.DB_PATH_CATTLE_GLOBAL）
        dry_run: True 只分析不执行

    Returns:
        {
            "total_tables": int,
            "total_rows": int,
            "duration_seconds": float,
            "errors": list[dict],
            "dry_run": bool,
        }
    """
    src_dir = Path(source_dir) if source_dir else settings.CATTLE_GLOBAL_SOURCE_DIR
    tgt_db = Path(target_db) if target_db else settings.DB_PATH_CATTLE_GLOBAL

    # 确保目标目录存在
    tgt_db.parent.mkdir(parents=True, exist_ok=True)

    # 1. 反射所有源 DB
    reflector = SchemaReflector(src_dir)
    plan = reflector.get_migration_plan()

    if not plan:
        logger.warning("No tables found to migrate")
        return {"total_tables": 0, "total_rows": 0, "duration_seconds": 0, "errors": [], "dry_run": dry_run}

    total_rows_expected: int = sum(item["row_count"] for item in plan)
    logger.info(
        "Migration plan: %d tables across %d sources, ~%d rows",
        len(plan),
        len(reflector._SOURCE_DB_MAP),
        total_rows_expected,
    )

    if dry_run:
        logger.info("DRY RUN — no data will be written to %s", tgt_db)
        return {
            "total_tables": len(plan),
            "total_rows": total_rows_expected,
            "duration_seconds": 0,
            "errors": [],
            "dry_run": True,
            "plan": plan,
        }

    # 2. 迁移
    start_time = time.monotonic()
    errors: list[dict] = []
    total_rows_migrated: int = 0
    total_tables_migrated: int = 0

    # 删除旧目标 DB（如有），全新创建
    if tgt_db.exists():
        logger.info("Removing existing target DB: %s", tgt_db)
        tgt_db.unlink()

    conn = sqlite3.connect(str(tgt_db))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=OFF")
    conn.execute("PRAGMA synchronous=NORMAL")

    try:
        for idx, item in enumerate(plan, start=1):
            source_name: str = item["source"]
            table_name: str = item["table"]
            full_name: str = item["full_name"]
            db_path: str = item["db_path"]
            row_count: int = item["row_count"]

            logger.info(
                "[%3d/%3d] %s  (%s rows)",
                idx, len(plan), full_name, f"{row_count:,}" if row_count else "?",
            )

            try:
                # ATTACH 源 DB
                attach_name = f"src_{source_name}"
                conn.execute(f"ATTACH DATABASE ? AS {attach_name}", (db_path,))

                # 创建目标表并复制数据
                # 使用 CREATE TABLE ... AS SELECT 一次性完成
                conn.execute(
                    f'CREATE TABLE "{full_name}" AS SELECT * FROM {attach_name}."{table_name}"'
                )

                # 验证行数
                cursor = conn.execute(f'SELECT COUNT(*) FROM "{full_name}"')
                actual_rows = cursor.fetchone()[0]
                if actual_rows != row_count:
                    logger.warning(
                        "  Row count mismatch for %s: expected %d, got %d",
                        full_name, row_count, actual_rows,
                    )

                total_rows_migrated += actual_rows
                total_tables_migrated += 1

                # DETACH
                conn.execute(f"DETACH DATABASE {attach_name}")

            except Exception as exc:
                error_info = {
                    "source": source_name,
                    "table": table_name,
                    "full_name": full_name,
                    "error": str(exc),
                }
                errors.append(error_info)
                logger.error("  FAILED: %s — %s", full_name, exc)
                # 尝试 DETACH 清理
                try:
                    conn.execute(f"DETACH DATABASE src_{source_name}")
                except Exception:
                    pass

        # 3. 创建 crawl_checkpoint 元数据表
        _create_checkpoint_table(conn)

        conn.commit()

    finally:
        conn.close()

    duration = time.monotonic() - start_time

    # 4. 输出摘要
    logger.info("=" * 60)
    logger.info("Migration complete: %d/%d tables, %d rows in %.1fs",
                 total_tables_migrated, len(plan), total_rows_migrated, duration)
    if errors:
        logger.warning("%d errors occurred", len(errors))
        for err in errors[:5]:
            logger.warning("  - %(full_name)s: %(error)s", err)
    logger.info("Target DB: %s (%.1f MB)", tgt_db, tgt_db.stat().st_size / 1024 / 1024 if tgt_db.exists() else 0)

    return {
        "total_tables": total_tables_migrated,
        "total_rows": total_rows_migrated,
        "duration_seconds": duration,
        "errors": errors,
        "dry_run": False,
        "target_db": str(tgt_db),
    }


def _create_checkpoint_table(conn: sqlite3.Connection) -> None:
    """在目标 DB 中创建 crawl_checkpoint 元数据表。"""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS crawl_checkpoint (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            source_name TEXT    NOT NULL,
            table_name  TEXT    NOT NULL,
            last_key    TEXT,
            last_fetched TEXT,
            total_rows  INTEGER NOT NULL DEFAULT 0,
            extra_state TEXT,
            UNIQUE(source_name, table_name)
        )
    """)
    logger.info("Created crawl_checkpoint table")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# CLI Entry Point
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def main() -> None:
    """CLI 入口：python -m backend.src.apps.crawler.cattle_global.migration.migrate_14_to_unified"""
    parser = argparse.ArgumentParser(
        description="Migrate 14 cattle source DBs → cattle_global.db",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Analyze only, do not write any data",
    )
    parser.add_argument(
        "--source-dir", type=Path, default=None,
        help="Source DB directory (default: CATTLE_GLOBAL_SOURCE_DIR)",
    )
    parser.add_argument(
        "--target-db", type=Path, default=None,
        help="Target DB path (default: DB_PATH_CATTLE_GLOBAL)",
    )
    parser.add_argument(
        "--verbose", "-v", action="store_true",
        help="Verbose logging",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    result = migrate_all(
        source_dir=args.source_dir,
        target_db=args.target_db,
        dry_run=args.dry_run,
    )

    if args.dry_run:
        print(f"\nDRY RUN: {result['total_tables']} tables, {result['total_rows']:,} rows would be migrated")
    else:
        print(f"\nMigrated {result['total_tables']} tables, {result['total_rows']:,} rows in {result['duration_seconds']:.1f}s")
        if result["errors"]:
            print(f"Errors: {len(result['errors'])}")
            for err in result["errors"][:10]:
                print(f"  - {err['full_name']}: {err['error']}")


if __name__ == "__main__":
    main()
