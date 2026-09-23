"""
SQLite → PostgreSQL 数据迁移工具
================================

将所有 SQLite 数据库迁移到 PostgreSQL，支持数据验证和回滚。

用法：
    # 检查迁移前置条件
    python -m backend.src.db.migrate_to_pg --check

    # 执行迁移（dry-run 模式）
    python -m backend.src.db.migrate_to_pg --dry-run

    # 执行迁移
    python -m backend.src.db.migrate_to_pg --execute

    # 验证数据
    python -m backend.src.db.migrate_to_pg --verify

环境变量：
    PG_DATABASE_URL — PostgreSQL 连接 URL
      格式: postgresql://user:password@host:5432/dbname

架构说明：
    - 源：SQLite（多个 .db 文件）
    - 目标：PostgreSQL（单个数据库，不同 schema 隔离）
    - 策略：unified.db → public schema，其他 DB → 独立 schema
    - 数据类型映射：TEXT → TEXT/VARCHAR, INTEGER → INTEGER/BIGINT, REAL → DOUBLE PRECISION
"""

import logging

logger = logging.getLogger(__name__)


import argparse
import logging
import sqlite3
import sys
from pathlib import Path

logger = logging.getLogger(__name__)

# ━━━ SQLite → PostgreSQL 类型映射 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

SQLITE_TO_PG_TYPE = {
    "INTEGER": "BIGINT",
    "TEXT": "TEXT",
    "REAL": "DOUBLE PRECISION",
    "BLOB": "BYTEA",
    "NUMERIC": "NUMERIC",
    "VARCHAR": "VARCHAR",
    "BOOLEAN": "BOOLEAN",
    "TIMESTAMP": "TIMESTAMP",
    "DATE": "DATE",
    "DATETIME": "TIMESTAMP",
}

# ━━━ Schema 映射 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# DB 文件名 → PostgreSQL schema 名
DB_SCHEMA_MAP = {
    "unified.db": "public",
    "logs.db": "logs",
    "article_management.db": "article",
    "profit_analysis.db": "profit",
    "beeftochina_prices.db": "beeftochina",
    "mooket_products.db": "mooket",
    "roujiaosuo_products.db": "roujiaosuo",
    "beef_cattle_articles.db": "beef_cattle",
    "customer_management.db": "customer",
    "market_insight.db": "market_insight",
    "base_data.db": "base_data",
}


def check_prerequisites(pg_url: str | None) -> dict:
    """检查迁移前置条件"""
    results = {"ready": True, "errors": [], "warnings": []}

    # 检查 PostgreSQL 连接
    if not pg_url:
        results["errors"].append("PG_DATABASE_URL 环境变量未设置")
        results["ready"] = False
    else:
        try:
            import psycopg2

            conn = psycopg2.connect(pg_url)
            conn.close()
            results["pg_connected"] = True
        except ImportError:
            results["errors"].append("psycopg2 未安装，请运行: pip install psycopg2-binary")
            results["ready"] = False
        except Exception as e:
            results["errors"].append(f"PostgreSQL 连接失败: {e}")
            results["ready"] = False

    # 检查 SQLite 数据库文件
    from backend.src.shared.core.config import settings

    db_dir = settings.DB_DIR
    if not db_dir.exists():
        results["errors"].append(f"数据库目录不存在: {db_dir}")
        results["ready"] = False
    else:
        db_files = list(db_dir.glob("*.db"))
        results["sqlite_files"] = [f.name for f in db_files]
        if not db_files:
            results["warnings"].append("未找到 SQLite 数据库文件")

    return results


def migrate_sqlite_to_pg(sqlite_path: Path, pg_url: str, schema: str, dry_run: bool = False) -> dict:
    """迁移单个 SQLite 数据库到 PostgreSQL

    Args:
        sqlite_path: SQLite 文件路径
        pg_url: PostgreSQL 连接 URL
        schema: 目标 PostgreSQL schema
        dry_run: 仅打印 SQL，不执行

    Returns:
        迁移结果统计
    """
    stats = {"tables": 0, "rows": 0, "errors": []}

    if not sqlite_path.exists():
        stats["errors"].append(f"SQLite 文件不存在: {sqlite_path}")
        return stats

    try:
        import psycopg2
        from psycopg2 import sql as pg_sql  # noqa: F401
    except ImportError:
        stats["errors"].append("psycopg2 未安装")
        return stats

    # 连接 SQLite
    sqlite_conn = sqlite3.connect(str(sqlite_path))
    sqlite_conn.row_factory = sqlite3.Row

    # 连接 PostgreSQL
    pg_conn = psycopg2.connect(pg_url)
    pg_conn.autocommit = dry_run  # dry-run 模式下每个语句独立提交
    pg_cur = pg_conn.cursor()

    try:
        # 创建 schema（如果不是 public）
        if schema != "public":
            create_schema_sql = f"CREATE SCHEMA IF NOT EXISTS {schema}"
            if dry_run:
                logger.info("[DRY-RUN] %s", create_schema_sql)
            else:
                pg_cur.execute(create_schema_sql)

        # 获取所有表
        sqlite_cur = sqlite_conn.cursor()
        sqlite_cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
        tables = [row[0] for row in sqlite_cur.fetchall()]

        for table_name in tables:
            # 安全：表名来自 sqlite_master 查询，额外加白名单格式校验
            if not table_name or not table_name.replace("_", "").isalnum():
                logger.warning("跳过非标准表名: %s", table_name)
                continue
            try:
                # 获取表结构
                sqlite_cur.execute(f'PRAGMA table_info("{table_name}")')
                columns = sqlite_cur.fetchall()

                # 构建 CREATE TABLE
                col_defs = []
                for col in columns:
                    col_name = col[1]
                    col_type = col[2].upper()
                    not_null = "NOT NULL" if col[3] else ""
                    pg_type = SQLITE_TO_PG_TYPE.get(col_type, "TEXT")

                    # 修正常见类型映射
                    if col_type == "":
                        pg_type = "TEXT"

                    prefix = f"{schema}." if schema != "public" else ""
                    col_defs.append(f'"{col_name}" {pg_type} {not_null}'.strip())

                dq = '"'
                # 主键
                sqlite_cur.execute(f'PRAGMA table_info("{table_name}")')
                pk_cols = [col[1] for col in sqlite_cur.fetchall() if col[5] > 0]
                if pk_cols:
                    col_defs.append(f"PRIMARY KEY ({', '.join(f'{dq}{c}{dq}' for c in pk_cols)})")

                prefix = f"{schema}." if schema != "public" else ""
                create_sql = f'CREATE TABLE IF NOT EXISTS {prefix}"{table_name}" (\n  {",  ".join(col_defs)}\n)'

                if dry_run:
                    logger.info("[DRY-RUN] %s", create_sql)
                else:
                    pg_cur.execute(create_sql)

                stats["tables"] += 1

                # 迁移数据
                sqlite_cur.execute(f'SELECT COUNT(*) FROM "{table_name}"')
                row_count = sqlite_cur.fetchone()[0]

                if row_count > 0 and not dry_run:
                    sqlite_cur.execute(f'SELECT * FROM "{table_name}"')
                    rows = sqlite_cur.fetchall()
                    col_names = [desc[0] for desc in sqlite_cur.description]

                    # 批量插入（每 500 行一批）
                    batch_size = 500
                    for i in range(0, len(rows), batch_size):
                        batch = rows[i : i + batch_size]
                        placeholders = ", ".join(["%s"] * len(col_names))
                        insert_sql = f'INSERT INTO {prefix}"{table_name}" ({", ".join(f"{dq}{c}{dq}" for c in col_names)}) VALUES ({placeholders})'

                        for row in batch:
                            # 将 None 转为 NULL，bytes 保持
                            values = [v if v is not None else None for v in row]
                            pg_cur.execute(insert_sql, values)

                        stats["rows"] += len(batch)

                elif dry_run and row_count > 0:
                    logger.info("[DRY-RUN] INSERT %d rows into %s%s", row_count, prefix, table_name)
                    stats["rows"] += row_count

            except Exception as e:
                error_msg = f"表 {table_name} 迁移失败: {e}"
                stats["errors"].append(error_msg)
                logger.error(error_msg)
                if not dry_run:
                    pg_conn.rollback()

        if not dry_run:
            pg_conn.commit()

    finally:
        sqlite_conn.close()
        pg_cur.close()
        pg_conn.close()

    return stats


def verify_migration(sqlite_path: Path, pg_url: str, schema: str) -> dict:
    """验证迁移数据完整性"""
    results = {"verified": True, "tables": {}, "errors": []}

    try:
        import psycopg2
    except ImportError:
        results["errors"].append("psycopg2 未安装")
        results["verified"] = False
        return results

    if not sqlite_path.exists():
        results["errors"].append(f"SQLite 文件不存在: {sqlite_path}")
        results["verified"] = False
        return results

    sqlite_conn = sqlite3.connect(str(sqlite_path))
    pg_conn = psycopg2.connect(pg_url)
    pg_cur = pg_conn.cursor()

    try:
        sqlite_cur = sqlite_conn.cursor()
        sqlite_cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
        tables = [row[0] for row in sqlite_cur.fetchall()]

        for table_name in tables:
            # 安全：表名来自 sqlite_master 查询，额外加白名单格式校验
            if not table_name or not table_name.replace("_", "").isalnum():
                results["errors"].append(f"跳过非标准表名: {table_name}")
                continue
            # SQLite 行数
            sqlite_cur.execute(f'SELECT COUNT(*) FROM "{table_name}"')
            sqlite_count = sqlite_cur.fetchone()[0]

            # PostgreSQL 行数
            prefix = f"{schema}." if schema != "public" else ""
            try:
                pg_cur.execute(f'SELECT COUNT(*) FROM {prefix}"{table_name}"')
                pg_count = pg_cur.fetchone()[0]

                match = sqlite_count == pg_count
                results["tables"][table_name] = {
                    "sqlite_rows": sqlite_count,
                    "pg_rows": pg_count,
                    "match": match,
                }
                if not match:
                    results["verified"] = False
            except Exception as e:
                results["tables"][table_name] = {"error": str(e)}
                results["verified"] = False

    finally:
        sqlite_conn.close()
        pg_cur.close()
        pg_conn.close()

    return results


def main():
    parser = argparse.ArgumentParser(description="SQLite → PostgreSQL 迁移工具")
    parser.add_argument("--check", action="store_true", help="检查迁移前置条件")
    parser.add_argument("--dry-run", action="store_true", help="仅打印 SQL，不执行迁移")
    parser.add_argument("--execute", action="store_true", help="执行迁移")
    parser.add_argument("--verify", action="store_true", help="验证迁移数据")
    parser.add_argument("--pg-url", default=None, help="PostgreSQL 连接 URL")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    import os

    pg_url = args.pg_url or os.environ.get("PG_DATABASE_URL")

    if args.check:
        results = check_prerequisites(pg_url)
        if results["ready"]:
            logger.info("[OK] 迁移前置条件检查通过")
        else:
            logger.warning("[FAIL] 迁移前置条件检查失败：")
            for e in results["errors"]:
                logger.info(f"  - {e}")
        for w in results.get("warnings", []):
            logger.info(f"[WARN]  {w}")
        if "sqlite_files" in results:
            logger.info(f"[PKG] 发现 {len(results['sqlite_files'])} 个 SQLite 文件")
        return

    if not pg_url:
        logger.warning("[FAIL] 请设置 PG_DATABASE_URL 环境变量或使用 --pg-url 参数")
        sys.exit(1)

    from backend.src.shared.core.config import settings

    db_dir = settings.DB_DIR

    if args.execute or args.dry_run:
        dry_run = args.dry_run
        total_stats = {"databases": 0, "tables": 0, "rows": 0, "errors": []}

        for db_file in db_dir.glob("*.db"):
            schema = DB_SCHEMA_MAP.get(db_file.name, db_file.stem)
            logger.info(f"\n{'[DRY-RUN] ' if dry_run else ''}迁移: {db_file.name} → schema: {schema}")

            stats = migrate_sqlite_to_pg(db_file, pg_url, schema, dry_run)
            total_stats["databases"] += 1
            total_stats["tables"] += stats["tables"]
            total_stats["rows"] += stats["rows"]
            total_stats["errors"].extend(stats["errors"])

            logger.info(f"  表: {stats['tables']}, 行: {stats['rows']}")
            if stats["errors"]:
                for e in stats["errors"]:
                    logger.warning(f"  [FAIL] {e}")

        logger.info(f"\n{'[DRY-RUN] ' if dry_run else ''}迁移统计:")
        logger.info(f"  数据库: {total_stats['databases']}")
        logger.info(f"  表: {total_stats['tables']}")
        logger.info(f"  行: {total_stats['rows']}")
        if total_stats["errors"]:
            logger.warning(f"  错误: {len(total_stats['errors'])}")

    elif args.verify:
        for db_file in db_dir.glob("*.db"):
            schema = DB_SCHEMA_MAP.get(db_file.name, db_file.stem)
            logger.info(f"\n验证: {db_file.name} → schema: {schema}")

            results = verify_migration(db_file, pg_url, schema)
            for table_name, table_result in results["tables"].items():
                if "error" in table_result:
                    logger.warning(f"  [FAIL] {table_name}: {table_result['error']}")
                elif table_result["match"]:
                    logger.info(f"  [OK] {table_name}: {table_result['sqlite_rows']} 行")
                else:
                    logger.warning(
                        f"  [FAIL] {table_name}: SQLite {table_result['sqlite_rows']} ≠ PG {table_result['pg_rows']}"
                    )

            if results["verified"]:
                logger.info("  [OK] 数据验证通过")
            else:
                logger.warning("  [FAIL] 数据验证失败")

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
