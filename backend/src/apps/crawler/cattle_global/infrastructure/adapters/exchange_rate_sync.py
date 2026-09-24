"""汇率同步适配器。

从 market_prices.db 的 mooket_macro_data 表读取美元兑人民币日度汇率，
按年聚合（年均值）后写入 cattle_usa.db 的 exchange_rate 表。

解决的问题：
- usda_market_price_db.py 查询 exchange_rate 表做 $/cwt → 元/kg 转换
- 原先表不存在，所有价格转换兜底硬编码 6.5 RMB/USD
- market_prices.db 已有真实汇率数据（牧集宏观数据），但未同步到 cattle_usa.db

DDL 对齐查询代码（year INTEGER + rate REAL），而非 ORM 模型（date + rate）。
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

from backend.src.shared.core.config import settings
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_year,
    record_fetch_meta,
    today_str,
)

logger = logging.getLogger(__name__)

# exchange_rate 表 DDL（对齐 usda_market_price_db.py 的查询: WHERE year = ?）
_DDL = """
CREATE TABLE IF NOT EXISTS exchange_rate (
    year INTEGER PRIMARY KEY,
    rate REAL NOT NULL,
    updated_at TEXT
)
"""


def sync_exchange_rates(target_db_path: str | Path, full_refresh: bool = False) -> dict:
    """从 market_prices.db 同步年度汇率到目标 DB。

    读取 mooket_macro_data 表中 factor_name 含「美元」「人民币」「汇率」
    或「USDCNY」的日度数据，按年份取均值后 upsert。

    增量策略：查询 exchange_rate 表已有 MAX(year)，若当前年份 <= last_year
    则直接返回；否则仅写入 > last_year 的年份。full_refresh=True 时跳过增量检查。

    Args:
        target_db_path: 目标 DB 路径（cattle_usa.db）
        full_refresh: 是否全量刷新（跳过增量检查）

    Returns:
        {"synced": int, "skipped": int, "errors": int}
    """
    market_db = str(settings.DB_PATH_MARKET_PRICES)

    if not Path(market_db).exists():
        logger.warning("Exchange rate sync: market_prices.db not found at %s", market_db)
        return {"synced": 0, "skipped": 0, "errors": 1}

    # 1. 从 market_prices.db 读取日度汇率
    try:
        src_conn = sqlite3.connect(market_db, timeout=30)
        src_conn.execute("PRAGMA journal_mode=WAL")
        src_conn.execute("PRAGMA synchronous=OFF")
        src_conn.execute("PRAGMA foreign_keys=ON")
        src_conn.row_factory = sqlite3.Row
        cur = src_conn.cursor()
        cur.execute(
            """
            SELECT date, metric_value
            FROM mooket_macro_data
            WHERE (factor_name LIKE '%美元%人民币%汇率%' OR factor_name LIKE '%USDCNY%')
              AND metric_value IS NOT NULL
              AND metric_value > 0
            ORDER BY date
            """
        )
        rows = cur.fetchall()
        src_conn.close()
    except Exception as exc:
        logger.error("Exchange rate sync: failed to read market_prices.db: %s", exc)
        return {"synced": 0, "skipped": 0, "errors": 1}

    if not rows:
        logger.warning("Exchange rate sync: no USD/CNY rates found in market_prices.db")
        return {"synced": 0, "skipped": 0, "errors": 0}

    # 2. 按年份聚合（年均值）
    year_rates: dict[int, list[float]] = {}
    for row in rows:
        dt = str(row["date"])
        # 日期格式可能是 YYYY-MM-DD 或 YYYY/MM/DD
        year_str = dt[:4]
        try:
            year = int(year_str)
        except ValueError:
            continue
        val = float(row["metric_value"])
        if val > 0:
            year_rates.setdefault(year, []).append(val)

    if not year_rates:
        logger.warning("Exchange rate sync: no valid year-rate pairs after aggregation")
        return {"synced": 0, "skipped": 0, "errors": 0}

    # 3. 写入目标 DB
    conn = sqlite3.connect(str(target_db_path), timeout=30)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")

    try:
        conn.execute(_DDL)

        # ── 增量检查：查询已有 MAX(year) ──
        last_year: int | None = None
        if not full_refresh:
            try:
                last_year = get_last_year(conn, "exchange_rate", "year")
            except Exception:
                last_year = None

        current_year = int(today_str()[:4])

        # 当前年份 <= last_year，说明已是最新，直接返回
        if not full_refresh and last_year is not None and current_year <= last_year:
            logger.info(
                "Exchange rate sync: already up to year %d (current %d), skipping",
                last_year, current_year,
            )
            try:
                record_fetch_meta(conn, "exchange_rate_sync", last_date=str(last_year))
            except Exception as exc:
                logger.debug("Exchange rate sync: record_fetch_meta failed: %s", exc)
            return {"synced": 0, "skipped": len(year_rates), "errors": 0}

        # 仅处理 > last_year 的年份
        skipped_years = 0
        if not full_refresh and last_year is not None:
            pending_years = {y: r for y, r in year_rates.items() if y > last_year}
            skipped_years = len(year_rates) - len(pending_years)
            if not pending_years:
                logger.info(
                    "Exchange rate sync: no new years after %d, skipping",
                    last_year,
                )
                try:
                    record_fetch_meta(conn, "exchange_rate_sync", last_date=str(last_year))
                except Exception as exc:
                    logger.debug("Exchange rate sync: record_fetch_meta failed: %s", exc)
                return {"synced": 0, "skipped": skipped_years, "errors": 0}
            year_rates = pending_years

        synced = 0
        for year, rates in sorted(year_rates.items()):
            avg_rate = round(sum(rates) / len(rates), 4)
            conn.execute(
                """
                INSERT INTO exchange_rate (year, rate, updated_at)
                VALUES (?, ?, datetime('now'))
                ON CONFLICT(year) DO UPDATE SET
                    rate = excluded.rate,
                    updated_at = excluded.updated_at
                """,
                (year, avg_rate),
            )
            synced += 1

        conn.commit()
        logger.info(
            "Exchange rate sync: %d years synced (range %d-%d)",
            synced,
            min(year_rates),
            max(year_rates),
        )
        try:
            _meta_last_year = max(year_rates) if year_rates else (last_year or current_year)
            record_fetch_meta(conn, "exchange_rate_sync", last_date=str(_meta_last_year))
        except Exception as exc:
            logger.debug("Exchange rate sync: record_fetch_meta failed: %s", exc)
        return {"synced": synced, "skipped": skipped_years, "errors": 0}

    except Exception as exc:
        logger.error("Exchange rate sync: failed to write to target DB: %s", exc)
        return {"synced": 0, "skipped": 0, "errors": 1}

    finally:
        conn.close()
