"""谷物期货采集适配器。

数据来源：yfinance (Yahoo Finance)
采集方式：yfinance API → DataFrame → 写入 cattle_climate.db

期货合约：
  ZC=F  : CBOT玉米连续合约 (USD/蒲式耳)
  ZS=F  : CBOT大豆连续合约 (USD/蒲式耳)
  ZW=F  : CBOT小麦连续合约 (USD/蒲式耳)

输出表：cattle_climate.db / grain_futures
  date, symbol, open, high, low, close, volume

依赖：pip install yfinance
频率：日度
"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
)
from backend.src.apps.crawler.infrastructure.db.connection_factory import connect

logger = logging.getLogger(__name__)

SOURCE = "grain_futures"

FUTURES_SYMBOLS = {
    # 饲料谷物
    "ZC=F": "CBOT玉米连续合约",
    "ZS=F": "CBOT大豆连续合约",
    "ZM=F": "CBOT豆粕连续合约",
    "ZL=F": "CBOT豆油连续合约",
    "ZW=F": "CBOT小麦连续合约",
    "KE=F": "KC硬红冬小麦连续合约",
    "ZO=F": "CBOT燕麦连续合约",
    # 活畜
    "LE=F": "CME活牛期货连续合约",
    "GF=F": "CME育肥牛期货连续合约",
    "HE=F": "CME瘦肉猪期货连续合约",
    # 乳制品
    "DC=F": "CME三级牛奶期货连续合约",
}


async def fetch_grain_futures(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 yfinance 下载谷物期货数据并写入源 DB。

    Args:
        source_db_path: 源 DB 路径（cattle_climate.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    import yfinance as yf

    total_inserted = 0
    total_skipped = 0
    total_errors = 0

    conn = connect(source_db_path)
    conn.execute("PRAGMA foreign_keys=ON")

    # 确保表存在
    conn.execute("""
        CREATE TABLE IF NOT EXISTS grain_futures (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            symbol TEXT NOT NULL,
            symbol_name TEXT,
            open REAL,
            high REAL,
            low REAL,
            close REAL,
            volume REAL,
            UNIQUE(date, symbol)
        )
    """)
    conn.commit()

    # 确保 fetch_state 表
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT,
            PRIMARY KEY (source, dataset, slice_key)
        )
    """)

    for symbol, name in FUTURES_SYMBOLS.items():
        try:
            logger.info("Grain futures: fetching %s (%s)", symbol, name)

            # 获取最近1年的数据（增量采集：检查最后日期；full_refresh 时从头开始）
            if full_refresh:
                start_date = "2020-01-01"
            else:
                cur = conn.execute("SELECT MAX(date) FROM grain_futures WHERE symbol=?", (symbol,))
                last_date = cur.fetchone()[0]
                start_date = last_date or "2020-01-01"
            # yfinance 的 start 参数是 inclusive 的，如果 last_date 已存在，
            # 从 last_date 开始会重新获取那天数据（UPSERT 覆盖，没问题）

            ticker = yf.Ticker(symbol)
            df = ticker.history(start=start_date, auto_adjust=False)

            if df.empty:
                logger.warning("Grain futures %s: no data returned", symbol)
                total_skipped += 1
                continue

            count = 0
            for idx, row in df.iterrows():
                date_str = idx.strftime("%Y-%m-%d")
                try:
                    conn.execute(
                        """
                        INSERT INTO grain_futures (date, symbol, symbol_name, open, high, low, close, volume)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(date, symbol) DO UPDATE SET
                            symbol_name=excluded.symbol_name,
                            open=excluded.open,
                            high=excluded.high,
                            low=excluded.low,
                            close=excluded.close,
                            volume=excluded.volume
                        """,
                        (
                            date_str,
                            symbol,
                            name,
                            float(row.get("Open", 0)) if row.get("Open") else None,
                            float(row.get("High", 0)) if row.get("High") else None,
                            float(row.get("Low", 0)) if row.get("Low") else None,
                            float(row.get("Close", 0)) if row.get("Close") else None,
                            float(row.get("Volume", 0)) if row.get("Volume") else None,
                        ),
                    )
                    count += 1
                except Exception as exc:
                    logger.debug("Grain futures %s insert %s: %s", symbol, date_str, exc)

            conn.execute(
                "INSERT OR REPLACE INTO fetch_state "
                "(source, dataset, slice_key, completed, row_count, updated_at, last_data_date) "
                "VALUES (?, ?, ?, 1, ?, datetime('now'), NULL)",
                (SOURCE, symbol, "latest", count),
            )
            conn.commit()
            total_inserted += count
            logger.info("Grain futures %s: done, %d rows", symbol, count)

        except Exception as exc:
            logger.error("Grain futures %s: %s", symbol, exc)
            total_errors += 1

    try:
        _last = get_last_date(conn, "grain_futures", "date")
        record_fetch_meta(conn, "grain_futures", last_date=_last, row_count=total_inserted)
    except Exception as _e:
        logger.warning(
            "Swallowed exception (non-fatal, observability added): %s",
            _e, exc_info=True,
        )

    conn.close()

    logger.info(
        "Grain futures fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted,
        total_skipped,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}
