import logging

logger = logging.getLogger(__name__)

"""
TimescaleDB 时序数据配置
========================

行情/K线数据专用存储，使用 PostgreSQL + TimescaleDB 扩展。
自动创建 hypertable，配置压缩策略和数据保留策略。

用法：
    # 初始化 TimescaleDB（创建扩展 + hypertable）
    python -m backend.src.db.timescaledb_setup --init

    # 查看现有 hypertable 状态
    python -m backend.src.db.timescaledb_setup --status

环境变量：
    PG_DATABASE_URL — PostgreSQL 连接 URL

架构说明：
    - 行情数据 → kline_data（1分钟/5分钟/日线 K线）
    - 分时数据 → minute_data（逐笔成交）
    - Tick 数据 → tick_data（L2 行情）
    - 所有时序表使用 TimescaleDB hypertable + 自动压缩 + 保留策略
"""

import argparse
import logging
import sys

logger = logging.getLogger(__name__)

# ━━━ Hypertable 定义 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# (表名, 时间列, 分区间隔, 压缩天数, 保留天数)
HYPERTABLE_CONFIG = [
    {
        "table": "kline_data",
        "time_column": "timestamp",
        "chunk_interval": "1 day",
        "compression_after": "7 days",
        "retention_days": 365,  # 1 年保留
        "columns": [
            ("symbol", "VARCHAR(20) NOT NULL"),
            ("period", "VARCHAR(10) NOT NULL"),  # 1m, 5m, 15m, 1h, 1d
            ("timestamp", "TIMESTAMPTZ NOT NULL"),
            ("open", "DOUBLE PRECISION"),
            ("high", "DOUBLE PRECISION"),
            ("low", "DOUBLE PRECISION"),
            ("close", "DOUBLE PRECISION"),
            ("volume", "BIGINT"),
            ("amount", "DOUBLE PRECISION"),
            ("turnover", "DOUBLE PRECISION"),
            ("source", "VARCHAR(20) DEFAULT 'akshare'"),  # 数据来源
        ],
        "indexes": [
            "CREATE INDEX IF NOT EXISTS idx_kline_symbol_period ON kline_data (symbol, period, timestamp DESC)",
        ],
    },
    {
        "table": "minute_data",
        "time_column": "timestamp",
        "chunk_interval": "1 day",
        "compression_after": "3 days",
        "retention_days": 90,  # 3 个月保留
        "columns": [
            ("symbol", "VARCHAR(20) NOT NULL"),
            ("timestamp", "TIMESTAMPTZ NOT NULL"),
            ("price", "DOUBLE PRECISION"),
            ("volume", "BIGINT"),
            ("amount", "DOUBLE PRECISION"),
            ("avg_price", "DOUBLE PRECISION"),
            ("source", "VARCHAR(20) DEFAULT 'akshare'"),
        ],
        "indexes": [
            "CREATE INDEX IF NOT EXISTS idx_minute_symbol ON minute_data (symbol, timestamp DESC)",
        ],
    },
    {
        "table": "tick_data",
        "time_column": "timestamp",
        "chunk_interval": "6 hours",
        "compression_after": "1 day",
        "retention_days": 30,  # 1 个月保留
        "columns": [
            ("symbol", "VARCHAR(20) NOT NULL"),
            ("timestamp", "TIMESTAMPTZ NOT NULL"),
            ("price", "DOUBLE PRECISION"),
            ("volume", "BIGINT"),
            ("type", "VARCHAR(5)"),  # buy/sell
            ("source", "VARCHAR(20) DEFAULT 'akshare'"),
        ],
        "indexes": [
            "CREATE INDEX IF NOT EXISTS idx_tick_symbol ON tick_data (symbol, timestamp DESC)",
        ],
    },
]


def init_timescaledb(pg_url: str, dry_run: bool = False) -> dict:
    """初始化 TimescaleDB：创建扩展 + hypertable + 压缩 + 保留策略

    Args:
        pg_url: PostgreSQL 连接 URL
        dry_run: 仅打印 SQL，不执行

    Returns:
        初始化结果
    """
    results = {"hypertables": [], "errors": []}

    try:
        import psycopg2
    except ImportError:
        results["errors"].append("psycopg2 未安装，请运行: pip install psycopg2-binary")
        return results

    conn = psycopg2.connect(pg_url)
    conn.autocommit = True
    cur = conn.cursor()

    try:
        # 1. 启用 TimescaleDB 扩展
        sql = "CREATE EXTENSION IF NOT EXISTS timescaledb"
        if dry_run:
            logger.info("[DRY-RUN] %s", sql)
        else:
            try:
                cur.execute(sql)
                logger.info("[OK] TimescaleDB 扩展已启用")
            except Exception as e:
                if "not found" in str(e).lower() or "could not open" in str(e).lower():
                    results["errors"].append(
                        "TimescaleDB 扩展未安装。请先安装：\n"
                        "  Docker: timescale/timescaledb:latest-pg15\n"
                        "  Linux: sudo apt install timescaledb-2-postgresql-15\n"
                        "  参考文档: https://docs.timescale.com/install/"
                    )
                    return results
                raise

        # 2. 创建各 hypertable
        for config in HYPERTABLE_CONFIG:
            table_name = config["table"]

            # 创建表
            col_defs = ", ".join(f'"{name}" {type_def}' for name, type_def in config["columns"])
            create_sql = f"CREATE TABLE IF NOT EXISTS {table_name} ({col_defs})"

            if dry_run:
                logger.info("[DRY-RUN] %s", create_sql)
            else:
                cur.execute(create_sql)

            # 转换为 hypertable
            time_col = config["time_column"]
            chunk_interval = config["chunk_interval"]

            # 检查是否已经是 hypertable
            if not dry_run:
                cur.execute(
                    "SELECT COUNT(*) FROM timescaledb_information.hypertables WHERE hypertable_name = %s",
                    (table_name,),
                )
                is_hypertable = cur.fetchone()[0] > 0

            if dry_run:
                hypertable_sql = (
                    f"SELECT create_hypertable('{table_name}', '{time_col}', "
                    f"chunk_time_interval => INTERVAL '{chunk_interval}', migrate_data => true)"
                )
                logger.info("[DRY-RUN] %s", hypertable_sql)
            elif not is_hypertable:
                hypertable_sql = f"""
                    SELECT create_hypertable('{table_name}', '{time_col}',
                        chunk_time_interval => INTERVAL '{chunk_interval}', migrate_data => true)
                """
                try:
                    cur.execute(hypertable_sql)
                    logger.info("[OK] Hypertable %s 已创建", table_name)
                except Exception as e:
                    if "already a hypertable" in str(e).lower():
                        logger.info("[SKIP] %s 已经是 hypertable", table_name)
                    else:
                        raise

            # 创建索引
            for idx_sql in config.get("indexes", []):
                if dry_run:
                    logger.info("[DRY-RUN] %s", idx_sql)
                else:
                    try:
                        cur.execute(idx_sql)
                    except Exception as e:
                        logger.debug("索引创建跳过: %s", e)

            # 启用压缩
            compression_after = config["compression_after"]
            compress_sql = (
                f"ALTER TABLE {table_name} SET (timescaledb.compress, "
                f"timescaledb.compress_segmentby = 'symbol', "
                f"timescaledb.compress_orderby = '{time_col} DESC')"
            )
            if dry_run:
                logger.info("[DRY-RUN] %s", compress_sql)
            else:
                try:
                    cur.execute(compress_sql)
                except Exception as e:
                    if "already set" in str(e).lower() or "compress" in str(e).lower():
                        pass
                    else:
                        logger.debug("压缩配置跳过: %s", e)

            # 添加压缩策略
            policy_sql = f"SELECT add_compression_policy('{table_name}', INTERVAL '{compression_after}')"
            if dry_run:
                logger.info("[DRY-RUN] %s", policy_sql)
            else:
                try:
                    cur.execute(policy_sql)
                except Exception as e:
                    if "already exists" in str(e).lower():
                        pass
                    else:
                        logger.debug("压缩策略跳过: %s", e)

            # 添加保留策略
            retention_days = config["retention_days"]
            retention_sql = f"SELECT add_retention_policy('{table_name}', INTERVAL '{retention_days} days')"
            if dry_run:
                logger.info("[DRY-RUN] %s", retention_sql)
            else:
                try:
                    cur.execute(retention_sql)
                except Exception as e:
                    if "already exists" in str(e).lower():
                        pass
                    else:
                        logger.debug("保留策略跳过: %s", e)

            results["hypertables"].append(
                {
                    "name": table_name,
                    "chunk_interval": chunk_interval,
                    "compression_after": compression_after,
                    "retention_days": retention_days,
                }
            )

    except Exception as e:
        results["errors"].append(f"初始化失败: {e}")
        logger.error("TimescaleDB 初始化错误: %s", e)
    finally:
        cur.close()
        conn.close()

    return results


def get_status(pg_url: str) -> dict:
    """查看 TimescaleDB 状态"""
    results = {"hypertables": [], "errors": []}

    try:
        import psycopg2
    except ImportError:
        results["errors"].append("psycopg2 未安装")
        return results

    conn = psycopg2.connect(pg_url)
    cur = conn.cursor()

    try:
        # 检查扩展是否已安装
        cur.execute("SELECT extname FROM pg_extension WHERE extname = 'timescaledb'")
        if not cur.fetchone():
            results["errors"].append("TimescaleDB 扩展未安装")
            return results

        # 获取 hypertable 列表
        cur.execute("SELECT hypertable_name, num_chunks, compression_enabled FROM timescaledb_information.hypertables")
        for row in cur.fetchall():
            results["hypertables"].append(
                {
                    "name": row[0],
                    "num_chunks": row[1],
                    "compression_enabled": row[2],
                }
            )

        # 获取压缩和保留策略
        cur.execute(
            "SELECT hypertable_name, schedule_interval, config "
            "FROM timescaledb_information.jobs "
            "WHERE proc_name IN ('policy_compression', 'policy_retention')"
        )
        for row in cur.fetchall():
            for ht in results["hypertables"]:
                if ht["name"] == row[0]:
                    ht["policy_interval"] = str(row[1])
                    break

    except Exception as e:
        results["errors"].append(f"状态查询失败: {e}")
    finally:
        cur.close()
        conn.close()

    return results


def main():
    parser = argparse.ArgumentParser(description="TimescaleDB 时序数据配置")
    parser.add_argument("--init", action="store_true", help="初始化 TimescaleDB")
    parser.add_argument("--status", action="store_true", help="查看 TimescaleDB 状态")
    parser.add_argument("--dry-run", action="store_true", help="仅打印 SQL，不执行")
    parser.add_argument("--pg-url", default=None, help="PostgreSQL 连接 URL")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    import os

    pg_url = args.pg_url or os.environ.get("PG_DATABASE_URL")

    if not pg_url:
        logger.warning("[FAIL] 请设置 PG_DATABASE_URL 环境变量或使用 --pg-url 参数")
        sys.exit(1)

    if args.init:
        results = init_timescaledb(pg_url, dry_run=args.dry_run)
        if results["hypertables"]:
            logger.info("\n[OK] TimescaleDB 初始化完成：")
            for ht in results["hypertables"]:
                print(
                    f"  - {ht['name']}: chunk={ht['chunk_interval']}, compress={ht['compression_after']}, retain={ht['retention_days']}d"
                )
        for e in results["errors"]:
            logger.warning(f"[FAIL] {e}")

    elif args.status:
        results = get_status(pg_url)
        if results["hypertables"]:
            logger.info("\n📊 TimescaleDB 状态：")
            for ht in results["hypertables"]:
                logger.info(f"  - {ht['name']}: chunks={ht['num_chunks']}, compressed={ht['compression_enabled']}")
        elif not results["errors"]:
            logger.info("[WARN]  未发现 hypertable")
        for e in results["errors"]:
            logger.warning(f"[FAIL] {e}")

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
