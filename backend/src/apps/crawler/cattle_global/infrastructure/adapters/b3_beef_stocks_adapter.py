"""B3 牛肉上市企业股价采集适配器。

数据来源：yfinance (Yahoo Finance) 主数据源，Alpha Vantage 作为 fallback
采集方式：
  1. 优先使用 yfinance API → DataFrame → 写入 cattle_brazil.db
  2. yfinance 返回空数据（如 JBSS3.SA 已 delisted）时，回退至 Alpha Vantage API

股票标的：
  JBSS3.SA  : JBS S.A.（全球最大肉类加工企业，双上市重组中）
  MBRF3.SA  : MBRF Global Foods (ex-Marfrig，2025年9月与BRF合并)
  BEEF3.SA  : Minerva Foods（南美最大牛肉出口商之一）

输出表：cattle_brazil.db / b3_beef_stocks
  date, symbol, symbol_name, open, high, low, close, volume, market_cap

依赖：pip install yfinance requests
频率：日度
"""

from __future__ import annotations

import logging
import time
from typing import Optional

import requests

from backend.src.apps.crawler.infrastructure.db.connection_factory import connect
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
)

logger = logging.getLogger(__name__)

SOURCE = "brazil_b3_stocks"

BEEF_STOCK_SYMBOLS = {
    "JBSS3.SA": "JBS S.A.",
    "MBRF3.SA": "MBRF Global Foods (ex-Marfrig)",
    "BEEF3.SA": "Minerva Foods",
}

# ── Alpha Vantage fallback 配置 ──
ALPHA_VANTAGE_API_KEY = "O4LTVW7D3XGQV9U9"
ALPHA_VANTAGE_URL = "https://www.alphavantage.co/query"
# yfinance symbol → Alpha Vantage symbol 映射（.SA → .SAO）
ALPHA_VANTAGE_SYMBOL_MAP: dict[str, str] = {
    "JBSS3.SA": "JBSS3.SAO",
    "MBRF3.SA": "MBRF3.SAO",
    "BEEF3.SA": "BEEF3.SAO",
}
# Alpha Vantage 免费版限流：每分钟 5 次，请求间隔至少 15 秒
ALPHA_VANTAGE_SLEEP_SECONDS = 12


def _fetch_from_alpha_vantage(av_symbol: str) -> list[dict]:
    """从 Alpha Vantage 获取日度行情数据（compact 模式，最近 100 天）。

    Alpha Vantage 免费版 outputsize=compact 只返回最近 100 个交易日数据，
    适用于增量采集场景（每次只取最新数据并 UPSERT）。
    Alpha Vantage 不支持指定开始日期，compact 模式固定返回最近 100 天。

    Args:
        av_symbol: Alpha Vantage 格式的股票代码（如 JBSS3.SAO）

    Returns:
        行情数据列表，按日期升序排列，每个元素包含：
        date, open, high, low, close, volume
    """
    params = {
        "function": "TIME_SERIES_DAILY",
        "symbol": av_symbol,
        "outputsize": "compact",
        "apikey": ALPHA_VANTAGE_API_KEY,
    }
    try:
        resp = requests.get(ALPHA_VANTAGE_URL, params=params, timeout=30)
        resp.raise_for_status()
        data = resp.json()
    except Exception as exc:
        logger.error("Alpha Vantage request failed for %s: %s", av_symbol, exc)
        return []

    time_series = data.get("Time Series (Daily)")
    if not time_series:
        note = data.get("Note") or data.get("Error Message") or "unknown"
        logger.warning("Alpha Vantage %s: no time series data, note=%s", av_symbol, note)
        return []

    rows: list[dict] = []
    for date_str, ohlcv in time_series.items():
        try:
            rows.append(
                {
                    "date": date_str,
                    "open": float(ohlcv.get("1. open", 0)),
                    "high": float(ohlcv.get("2. high", 0)),
                    "low": float(ohlcv.get("3. low", 0)),
                    "close": float(ohlcv.get("4. close", 0)),
                    "volume": float(ohlcv.get("5. volume", 0)),
                }
            )
        except (ValueError, TypeError) as exc:
            logger.debug("Alpha Vantage %s parse %s: %s", av_symbol, date_str, exc)

    rows.sort(key=lambda r: r["date"])
    logger.info("Alpha Vantage %s: got %d rows", av_symbol, len(rows))
    return rows


def _upsert_stock_rows(
    conn,
    rows: list[dict],
    symbol: str,
    name: str,
    market_cap: Optional[float],
) -> int:
    """将行情数据行 UPSERT 到 b3_beef_stocks 表。

    Args:
        conn: 数据库连接
        rows: 行情数据列表，每个元素包含 date/open/high/low/close/volume
        symbol: 股票代码
        name: 股票名称
        market_cap: 市值（可能为 None）

    Returns:
        成功写入的行数
    """
    count = 0
    for row in rows:
        try:
            conn.execute(
                """
                INSERT INTO b3_beef_stocks (date, symbol, symbol_name, open, high, low, close, volume, market_cap)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(date, symbol) DO UPDATE SET
                    symbol_name=excluded.symbol_name,
                    open=excluded.open,
                    high=excluded.high,
                    low=excluded.low,
                    close=excluded.close,
                    volume=excluded.volume,
                    market_cap=excluded.market_cap
                """,
                (
                    row["date"],
                    symbol,
                    name,
                    row.get("open"),
                    row.get("high"),
                    row.get("low"),
                    row.get("close"),
                    row.get("volume"),
                    market_cap,
                ),
            )
            count += 1
        except Exception as exc:
            logger.debug("B3 beef stocks %s insert %s: %s", symbol, row.get("date"), exc)
    return count


async def fetch_b3_beef_stocks(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 yfinance（回退 Alpha Vantage）下载 B3 牛肉上市企业股价并写入源 DB。

    采集策略：
      1. 优先使用 yfinance 获取数据
      2. 若 yfinance 返回空数据（如标的已 delisted），回退至 Alpha Vantage
      3. Alpha Vantage compact 模式返回最近 100 天数据，增量采集时直接 UPSERT

    Args:
        source_db_path: 源 DB 路径（cattle_brazil.db）
        full_refresh: 是否全量刷新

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
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS b3_beef_stocks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            symbol TEXT NOT NULL,
            symbol_name TEXT,
            open REAL,
            high REAL,
            low REAL,
            close REAL,
            volume REAL,
            market_cap REAL,
            UNIQUE(date, symbol)
        )
    """
    )
    conn.commit()

    # 确保 fetch_state 表
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT,
            PRIMARY KEY (source, dataset, slice_key)
        )
    """
    )

    for symbol, name in BEEF_STOCK_SYMBOLS.items():
        try:
            logger.info("B3 beef stocks: fetching %s (%s)", symbol, name)

            # 增量采集：检查最后日期；full_refresh 时从头开始
            if full_refresh:
                start_date = "2020-01-01"
            else:
                cur = conn.execute(
                    "SELECT MAX(date) FROM b3_beef_stocks WHERE symbol=?", (symbol,)
                )
                last_date = cur.fetchone()[0]
                start_date = last_date or "2020-01-01"

            # ── 主数据源：yfinance ──
            ticker = yf.Ticker(symbol)
            df = ticker.history(start=start_date, auto_adjust=False)

            stock_rows: list[dict] = []
            market_cap: Optional[float] = None

            if not df.empty:
                # yfinance 有数据，获取市值信息
                try:
                    market_cap = ticker.info.get("marketCap", None)
                except Exception:
                    market_cap = None

                for idx, row in df.iterrows():
                    stock_rows.append(
                        {
                            "date": idx.strftime("%Y-%m-%d"),
                            "open": float(row.get("Open", 0)) if row.get("Open") else None,
                            "high": float(row.get("High", 0)) if row.get("High") else None,
                            "low": float(row.get("Low", 0)) if row.get("Low") else None,
                            "close": float(row.get("Close", 0)) if row.get("Close") else None,
                            "volume": float(row.get("Volume", 0)) if row.get("Volume") else None,
                        }
                    )
                logger.info(
                    "B3 beef stocks %s: yfinance returned %d rows", symbol, len(stock_rows)
                )
            else:
                # ── Fallback：Alpha Vantage ──
                logger.warning(
                    "B3 beef stocks %s: yfinance returned no data, "
                    "falling back to Alpha Vantage",
                    symbol,
                )
                av_symbol = ALPHA_VANTAGE_SYMBOL_MAP.get(symbol)
                if av_symbol:
                    stock_rows = _fetch_from_alpha_vantage(av_symbol)
                    # Alpha Vantage 不支持指定开始日期，compact 模式只返回最近 100 天
                    # 增量采集时直接获取全部 100 天然后 UPSERT 即可
                    # 避免限流：每次 Alpha Vantage 请求后等待
                    time.sleep(ALPHA_VANTAGE_SLEEP_SECONDS)
                else:
                    logger.warning(
                        "B3 beef stocks %s: no Alpha Vantage symbol mapping", symbol
                    )

            if not stock_rows:
                logger.warning("B3 beef stocks %s: no data from any source", symbol)
                total_skipped += 1
                continue

            # 写入数据库（UPSERT）
            count = _upsert_stock_rows(conn, stock_rows, symbol, name, market_cap)

            conn.execute(
                "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,?,datetime('now'))",
                (SOURCE, f"b3_beef_stocks_{symbol}", "latest", count),
            )
            conn.commit()
            total_inserted += count
            logger.info("B3 beef stocks %s: done, %d rows", symbol, count)

        except Exception as exc:
            logger.error("B3 beef stocks %s: %s", symbol, exc)
            total_errors += 1

    try:
        _last = get_last_date(conn, "b3_beef_stocks", "date")
        record_fetch_meta(conn, "b3_beef_stocks", last_date=_last, row_count=total_inserted)
    except Exception as _e:
        logger.warning(
            "Swallowed exception (non-fatal, observability added): %s",
            _e, exc_info=True,
        )

    conn.close()

    logger.info(
        "B3 beef stocks fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted,
        total_skipped,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}
