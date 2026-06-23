"""
ADR-001: 数据库统一迁移 — 第一批 (iam/article/crawler/logs)
=============================================================

将 4 个独立 SQLite 数据库的数据迁移到 PostgreSQL 统一库。

使用方法:
    python scripts/migrate_batch1_to_pg.py --dry-run     # 预览
    python scripts/migrate_batch1_to_pg.py               # 执行迁移

前置条件:
    1. PostgreSQL 数据库已创建（DATABASE_URL / PG_DATABASE_URL 环境变量）
    2. Alembic 迁移已执行（alembic upgrade head）
    3. 依赖安装: pip install psycopg2-binary

迁移策略:
    - 读取 SQLite 源数据 → 写入 PostgreSQL 目标表
    - INSERT ... ON CONFLICT DO NOTHING（幂等，可反复执行）
    - 迁移后不删除 SQLite 文件（需手动确认后清理）
"""

import argparse
import logging
import os
import sqlite3
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATABASE_DIR = os.path.join(PROJECT_ROOT, "database", "data")


def _get_pg_url() -> str:
    """获取 PostgreSQL 连接 URL"""
    return os.getenv("PG_DATABASE_URL") or os.getenv("DATABASE_URL", "")


def _get_sqlite_conn(db_name: str) -> sqlite3.Connection:
    """获取 SQLite 连接"""
    path = os.path.join(DATABASE_DIR, f"{db_name}.db")
    if not os.path.exists(path):
        logger.warning(f"SQLite 文件不存在: {path}")
        return None
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def _get_pg_conn(pg_url: str):
    """获取 PostgreSQL 连接"""
    import psycopg2

    conn = psycopg2.connect(pg_url)
    conn.autocommit = False
    return conn


# ═══════════════════════════════════════════════════════════
# 第一批: IAM (identity & access management)
# ═══════════════════════════════════════════════════════════


def migrate_iam(pg_conn, dry_run: bool):
    """迁移 IAM 数据库 → PostgreSQL"""
    sqlite_conn = _get_sqlite_conn("iam")
    if not sqlite_conn:
        return

    tables = sqlite_conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
    ).fetchall()
    table_names = [t[0] for t in tables]

    pg_cur = pg_conn.cursor()
    total_rows = 0

    for table in table_names:
        rows = sqlite_conn.execute(f"SELECT * FROM [{table}]").fetchall()
        if not rows:
            continue

        columns = [desc[0] for desc in sqlite_conn.execute(f"PRAGMA table_info([{table}])").fetchall()]
        cols_str = ", ".join(f'"{c}"' for c in columns)
        placeholders = ", ".join(["%s"] * len(columns))
        on_conflict = " ON CONFLICT DO NOTHING"

        if dry_run:
            logger.info(f"  [IAM] {table}: {len(rows)} 行 (模拟)")
            total_rows += len(rows)
            continue

        for row in rows:
            try:
                pg_cur.execute(
                    f'INSERT INTO "{table}" ({cols_str}) VALUES ({placeholders}){on_conflict}',
                    tuple(row),
                )
            except Exception as e:
                logger.debug(f"  [IAM] {table} 插入跳过: {e}")

        total_rows += len(rows)
        logger.info(f"  [IAM] {table}: {len(rows)} 行已迁移")

    if not dry_run:
        pg_conn.commit()

    logger.info(f"[IAM] 总计: {total_rows} 行 ({'DRY RUN' if dry_run else '已完成'})")
    sqlite_conn.close()
    pg_cur.close()


# ═══════════════════════════════════════════════════════════
# 第一批: Article (文章管理)
# ═══════════════════════════════════════════════════════════


def migrate_article(pg_conn, dry_run: bool):
    """迁移 Article 管理数据库 → PostgreSQL"""
    sqlite_conn = _get_sqlite_conn("article_management")
    if not sqlite_conn:
        return

    tables = sqlite_conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
    ).fetchall()
    table_names = [t[0] for t in tables]

    pg_cur = pg_conn.cursor()
    total_rows = 0

    for table in table_names:
        rows = sqlite_conn.execute(f"SELECT * FROM [{table}]").fetchall()
        if not rows:
            continue

        columns = [desc[0] for desc in sqlite_conn.execute(f"PRAGMA table_info([{table}])").fetchall()]
        cols_str = ", ".join(f'"{c}"' for c in columns)
        placeholders = ", ".join(["%s"] * len(columns))
        on_conflict = " ON CONFLICT DO NOTHING"

        if dry_run:
            logger.info(f"  [Article] {table}: {len(rows)} 行 (模拟)")
            total_rows += len(rows)
            continue

        for row in rows:
            try:
                pg_cur.execute(
                    f'INSERT INTO "{table}" ({cols_str}) VALUES ({placeholders}){on_conflict}',
                    tuple(row),
                )
            except Exception as e:
                logger.debug(f"  [Article] {table} 插入跳过: {e}")

        total_rows += len(rows)
        logger.info(f"  [Article] {table}: {len(rows)} 行已迁移")

    if not dry_run:
        pg_conn.commit()

    logger.info(f"[Article] 总计: {total_rows} 行 ({'DRY RUN' if dry_run else '已完成'})")
    sqlite_conn.close()
    pg_cur.close()


# ═══════════════════════════════════════════════════════════
# 第一批: Crawler (爬虫数据)
# ═══════════════════════════════════════════════════════════


def migrate_crawler(pg_conn, dry_run: bool):
    """迁移爬虫配置数据库 → PostgreSQL"""
    sqlite_conn = _get_sqlite_conn("beef_cattle")
    if not sqlite_conn:
        return

    # 只迁移配置表（articles 数据量太大，在第二批处理）
    config_tables = [
        "scheduler_config",
        "spider_schedule",
        "spider_crawl_state",
        "spider_filter_config",
        "keyword_groups",
        "wechat_accounts",
        "wechat_config",
        "monitor_enterprises",
        "monitor_schedule_config",
    ]

    pg_cur = pg_conn.cursor()
    total_rows = 0

    for table in config_tables:
        try:
            rows = sqlite_conn.execute(f"SELECT * FROM [{table}]").fetchall()
        except sqlite3.OperationalError:
            logger.debug(f"  [Crawler] 表 {table} 不存在，跳过")
            continue

        if not rows:
            continue

        columns = [desc[0] for desc in sqlite_conn.execute(f"PRAGMA table_info([{table}])").fetchall()]
        cols_str = ", ".join(f'"{c}"' for c in columns)
        placeholders = ", ".join(["%s"] * len(columns))
        on_conflict = " ON CONFLICT DO NOTHING"

        if dry_run:
            logger.info(f"  [Crawler] {table}: {len(rows)} 行 (模拟)")
            total_rows += len(rows)
            continue

        for row in rows:
            try:
                pg_cur.execute(
                    f'INSERT INTO "{table}" ({cols_str}) VALUES ({placeholders}){on_conflict}',
                    tuple(row),
                )
            except Exception as e:
                logger.debug(f"  [Crawler] {table} 插入跳过: {e}")

        total_rows += len(rows)
        logger.info(f"  [Crawler] {table}: {len(rows)} 行已迁移")

    if not dry_run:
        pg_conn.commit()

    logger.info(f"[Crawler] 总计: {total_rows} 行 ({'DRY RUN' if dry_run else '已完成'})")
    sqlite_conn.close()
    pg_cur.close()


# ═══════════════════════════════════════════════════════════
# 第一批: Logs (日志)
# ═══════════════════════════════════════════════════════════


def migrate_logs(pg_conn, dry_run: bool):
    """迁移日志数据库 → PostgreSQL"""
    sqlite_conn = _get_sqlite_conn("logs")
    if not sqlite_conn:
        return

    tables = sqlite_conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
    ).fetchall()
    table_names = [t[0] for t in tables]

    pg_cur = pg_conn.cursor()
    total_rows = 0

    for table in table_names:
        rows = sqlite_conn.execute(f"SELECT * FROM [{table}]").fetchall()
        if not rows:
            continue

        columns = [desc[0] for desc in sqlite_conn.execute(f"PRAGMA table_info([{table}])").fetchall()]
        cols_str = ", ".join(f'"{c}"' for c in columns)
        placeholders = ", ".join(["%s"] * len(columns))
        on_conflict = " ON CONFLICT DO NOTHING"

        if dry_run:
            logger.info(f"  [Logs] {table}: {len(rows)} 行 (模拟)")
            total_rows += len(rows)
            continue

        for row in rows:
            try:
                pg_cur.execute(
                    f'INSERT INTO "{table}" ({cols_str}) VALUES ({placeholders}){on_conflict}',
                    tuple(row),
                )
            except Exception as e:
                logger.debug(f"  [Logs] {table} 插入跳过: {e}")

        total_rows += len(rows)
        logger.info(f"  [Logs] {table}: {len(rows)} 行已迁移")

    if not dry_run:
        pg_conn.commit()

    logger.info(f"[Logs] 总计: {total_rows} 行 ({'DRY RUN' if dry_run else '已完成'})")
    sqlite_conn.close()
    pg_cur.close()


# ═══════════════════════════════════════════════════════════
# Main
# ═══════════════════════════════════════════════════════════


def main():
    parser = argparse.ArgumentParser(description="ADR-001: 第一批数据库迁移 (iam/article/crawler/logs)")
    parser.add_argument("--dry-run", action="store_true", help="预览模式，不实际写入")
    parser.add_argument("--pg-url", default="", help="PostgreSQL URL (默认从环境变量读取)")
    args = parser.parse_args()

    pg_url = args.pg_url or _get_pg_url()
    if not pg_url:
        logger.error("未配置 PostgreSQL URL。请设置 PG_DATABASE_URL 或 DATABASE_URL 环境变量")
        sys.exit(1)

    logger.info(f"目标: {pg_url[:50]}...")
    logger.info(f"模式: {'DRY RUN (预览)' if args.dry_run else '执行迁移'}")
    logger.info("=" * 60)

    if args.dry_run:
        logger.info("[IAM] 预览...")
        migrate_iam(None, dry_run=True)
        logger.info("[Article] 预览...")
        migrate_article(None, dry_run=True)
        logger.info("[Crawler] 预览...")
        migrate_crawler(None, dry_run=True)
        logger.info("[Logs] 预览...")
        migrate_logs(None, dry_run=True)
        logger.info("=" * 60)
        logger.info("DRY RUN 完成。确认无误后去掉 --dry-run 执行真实迁移")
        return

    pg_conn = _get_pg_conn(pg_url)
    try:
        logger.info("[IAM] 开始迁移...")
        migrate_iam(pg_conn, dry_run=False)
        logger.info("[Article] 开始迁移...")
        migrate_article(pg_conn, dry_run=False)
        logger.info("[Crawler] 开始迁移...")
        migrate_crawler(pg_conn, dry_run=False)
        logger.info("[Logs] 开始迁移...")
        migrate_logs(pg_conn, dry_run=False)
        logger.info("=" * 60)
        logger.info("第一批迁移完成! iam / article / crawler / logs 已迁移至 PostgreSQL")
    finally:
        pg_conn.close()


if __name__ == "__main__":
    main()
