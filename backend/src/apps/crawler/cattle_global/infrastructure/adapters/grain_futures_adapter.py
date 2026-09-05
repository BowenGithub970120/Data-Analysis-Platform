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

import asyncio
import logging
import sqlite3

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

    # Yahoo 对非代理出口 IP 严格限流（YFRateLimitError），配置 YF_PROXY 后走 VPN/代理
    from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import (
        get_yfinance_proxy,
    )

    _yf_proxy = get_yfinance_proxy()

    # yfinance cookie jar 非线程安全，所有 yfinance 调用（含配置写入）必须经全局互斥锁
    # 串行化，避免 fetch-all 并行时与其他源（b3_beef_stocks）并发读写 cookies.db 导致
    # cookie/crumb 失配。
    from backend.src.apps.crawler.cattle_global.infrastructure.shared.yfinance_guard import (
        set_yfinance_proxy,
        yf_call,
    )

    if _yf_proxy:
        await asyncio.to_thread(yf_call, set_yfinance_proxy, _yf_proxy)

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
    # 统一为 7 列形态（含 last_data_date），与下方 INSERT 的 7 值显式列清单对齐——
    # 否则独立库/先于此 adapter 建表时，DDL 6 列 + INSERT 7 列会在运行时报
    # "table fetch_state has 7 columns but 6 values were supplied"（#3 修复）。
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT, last_data_date TEXT DEFAULT '',
            PRIMARY KEY (source, dataset, slice_key)
        )
    """)
    # 幂等迁移：旧库 fetch_state 可能为 6 列（缺 last_data_date），补列对齐 7 列形态。
    try:
        cols = [r[1] for r in conn.execute("PRAGMA table_info(fetch_state)").fetchall()]
        if "last_data_date" not in cols:
            conn.execute("ALTER TABLE fetch_state ADD COLUMN last_data_date TEXT DEFAULT ''")
            conn.commit()
            logger.info("Grain futures: migrated fetch_state to add last_data_date column")
    except sqlite3.OperationalError:
        pass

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

            # yfinance 无原生 async，同步调用放到线程池避免阻塞事件循环；
            # 经 yf_call 全局互斥锁串行化，保护进程内单例 cookie jar。
            ticker = await asyncio.to_thread(yf_call, yf.Ticker, symbol)
            df = await asyncio.to_thread(
                yf_call, ticker.history, start=start_date, auto_adjust=False
            )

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
