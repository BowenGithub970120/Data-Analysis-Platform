"""巴西 CEPEA/ESALQ 价格 XLS 下载适配器。

数据来源：CEPEA (Centro de Estudos Avançados em Economia Aplicada) / ESALQ。
下载方式：XLS 文件下载 → 解析 → 写入源 DB。

指标覆盖（2026-07-22 增强）：
- 活牛价格 (Boi Gordo, BRL/@)
- 饲料价格 (玉米/豆粕, BRL/60kg bag) — 新增
- B3 活牛期货 (BGI, BRL/@) — 新增

迁移自 cattle_global/src/scrape/scrape_cepea_brazil.py (330 行)。
"""

from __future__ import annotations

import asyncio
import logging
import re
import tempfile
from pathlib import Path
from typing import Any

import aiohttp
import pandas as pd

from backend.src.apps.crawler.infrastructure.db.connection_factory import connect

logger = logging.getLogger(__name__)

SOURCE = "brazil_cepea"

# CEPEA 价格指标 URL
CEPEA_URLS = [
    {
        "key": "cepea_cattle_price",
        "table": "cepea_precos",
        "desc": "CEPEA/ESALQ 活牛价格 (BRL/@)",
        "url": "https://www.cepea.esalq.usp.br/br/indicador/series/boi-gordo.aspx",
        "product": "Boi Gordo",
        "category": "cattle",
    },
    {
        "key": "cepea_corn_price",
        "table": "cepea_precos",
        "desc": "CEPEA/ESALQ 玉米价格 (BRL/60kg)",
        "url": "https://www.cepea.esalq.usp.br/br/indicador/series/milho.aspx",
        "product": "Milho",
        "category": "feed",
    },
    {
        "key": "cepea_soymeal_price",
        "table": "cepea_precos",
        "desc": "CEPEA/ESALQ 豆粕价格 (BRL/ton)",
        "url": "https://www.cepea.esalq.usp.br/br/indicador/series/farelo-soja.aspx",
        "product": "Farelo de Soja",
        "category": "feed",
    },
]

# B3 活牛期货 (BGI — Boi Gordo Index) 同月连续合约策略
# BGI=F 已退市，改为追踪具体合约并实现同月滚动
# 月份代码：F(1) G(2) H(3) J(4) K(5) M(6) N(7) Q(8) U(9) V(10) X(11) Z(12)
_B3_MONTH_CODES = ["F", "G", "H", "J", "K", "M", "N", "Q", "U", "V", "X", "Z"]

HTTP_TIMEOUT = 30
HTTP_RETRIES = 3


async def fetch_brazil_cepea(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 CEPEA 下载活牛价格 XLS 数据并写入源 DB。

    Args:
        source_db_path: 源 DB 路径（cattle_brazil.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    total_inserted = 0
    total_errors = 0

    conn = connect(source_db_path)
    conn.execute("PRAGMA foreign_keys=ON")

    # 确保统一的 cepea_precos 表
    conn.execute("""
        CREATE TABLE IF NOT EXISTS cepea_precos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            product TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'cattle',
            value REAL,
            unit TEXT,
            inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
            UNIQUE(date, product)
        )
    """)
    # 迁移旧表 cepea_cattle_price → cepea_precos
    _migrate_cepea_precos(conn)
    conn.commit()

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
        "Accept-Encoding": "gzip, deflate, br",
        "Referer": "https://www.cepea.esalq.usp.br/br/indicador/boi-gordo.aspx",
        "Connection": "keep-alive",
        "Cache-Control": "max-age=0",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "same-origin",
        "Upgrade-Insecure-Requests": "1",
    }

    timeout = aiohttp.ClientTimeout(total=HTTP_TIMEOUT)

    try:
        async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
            for src in CEPEA_URLS:
                key = src["key"]
                _table_name = src["table"]

                cur = conn.execute(
                    "SELECT completed FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
                    (SOURCE, key, "latest"),
                )
                row = cur.fetchone()
                if row and row[0]:
                    logger.debug("CEPEA %s: already fetched, skip", key)
                    continue

                logger.info("CEPEA: fetching %s (%s)", key, src["desc"])

                try:
                    async with session.get(src["url"]) as resp:
                        if resp.status != 200:
                            logger.warning("CEPEA %s: HTTP %d", key, resp.status)
                            total_errors += 1
                            continue

                        html = await resp.text()

                    # 从 HTML 页面提取 XLS 下载链接
                    xls_url = _extract_xls_url(html, src["url"])
                    if not xls_url:
                        logger.warning("CEPEA %s: could not find XLS download link", key)
                        total_errors += 1
                        continue

                    # 下载 XLS
                    async with session.get(xls_url) as resp2:
                        if resp2.status != 200:
                            logger.warning("CEPEA %s XLS: HTTP %d", key, resp2.status)
                            total_errors += 1
                            continue

                        content = await resp2.read()

                    # 解析 XLS，并注入 product/category 元数据
                    rows = _parse_cepea_xls(content, key, src.get("product", ""), src.get("category", "cattle"))

                    if not rows:
                        logger.warning("CEPEA %s: no data rows", key)
                        conn.execute(
                            "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,0,datetime('now'))",
                            (SOURCE, key, "latest"),
                        )
                        conn.commit()
                        continue

                    # 写入统一表 cepea_precos
                    count = _insert_cepea_precos(conn, rows)
                    conn.execute(
                        "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,?,datetime('now'))",
                        (SOURCE, key, "latest", count),
                    )
                    conn.commit()
                    total_inserted += count
                    logger.info("CEPEA %s: done, %d rows", key, count)

                    # 请求间延迟，降低反爬拦截概率
                    await asyncio.sleep(2)

                except Exception as exc:
                    logger.error("CEPEA %s: %s", key, exc)
                    total_errors += 1

    finally:
        conn.close()

    logger.info("CEPEA fetch complete: inserted=%d, errors=%d", total_inserted, total_errors)
    return {"inserted": total_inserted, "skipped": 0, "errors": total_errors}


def _extract_xls_url(html: str, base_url: str) -> str | None:
    """从 CEPEA HTML 页面提取 XLS 下载链接。"""
    # 常见模式：href="...xls" 或 href="...xlsx"
    patterns = [
        r'href="([^"]*\.xlsx?)"',
        r'href="([^"]*\.xls\b[^"]*)"',
    ]
    for pattern in patterns:
        matches = re.findall(pattern, html, re.IGNORECASE)
        if matches:
            url = matches[0]
            if not url.startswith("http"):
                from urllib.parse import urljoin

                url = urljoin(base_url, url)
            return url
    return None


def _parse_cepea_xls(data: bytes, source_key: str, product: str = "", category: str = "cattle") -> list[dict[str, Any]]:
    """解析 CEPEA XLS 数据。

    Args:
        data: XLS 文件二进制数据
        source_key: 数据源标识
        product: 产品名称 (e.g. "Boi Gordo", "Milho")
        category: 产品类别 (e.g. "cattle", "feed")

    Returns:
        标准化行列表: [{date, product, category, value, unit}, ...]
    """
    with tempfile.NamedTemporaryFile(suffix=".xls", delete=False) as tmp:
        tmp.write(data)
        tmp_path = tmp.name

    try:
        # CEPEA 通常用 .xls 格式（xlrd 引擎）
        raw = pd.read_excel(tmp_path, engine="xlrd", header=None)
    except Exception:
        logger.exception("Unexpected error in brazil_cepea")

        try:
            raw = pd.read_excel(tmp_path, engine="openpyxl", header=None)
        except Exception as exc:
            logger.warning("CEPEA %s: parse error: %s", source_key, exc)
            return []
    finally:
        Path(tmp_path).unlink(missing_ok=True)

    if raw.empty:
        return []

    # 查找日期列和数值列
    date_col = None
    value_cols = []
    for col in raw.columns:
        first_val = raw[col].iloc[0] if len(raw) > 0 else None
        if isinstance(first_val, str) and re.match(r"\d{2}/\d{2}/\d{4}", str(first_val)):
            date_col = col
        elif pd.api.types.is_numeric_dtype(raw[col]):
            value_cols.append(col)

    if date_col is None:
        # 尝试第一列
        date_col = raw.columns[0]
        value_cols = [c for c in raw.columns[1:] if pd.api.types.is_numeric_dtype(raw[c])]

    # 提取数据行 — 使用统一格式 {date, product, category, value}
    rows = []
    for _, row_data in raw.iterrows():
        date_val = row_data[date_col]
        if pd.isna(date_val):
            continue

        date_str = str(date_val)
        # CEPEA 日期格式通常为 DD/MM/YYYY，尝试标准化
        try:
            if "/" in date_str:
                parts = date_str.split("/")
                if len(parts) == 3 and len(parts[2]) == 4:
                    date_str = f"{parts[2]}-{parts[1].zfill(2)}-{parts[0].zfill(2)}"
        except Exception:
            pass  # 日期格式不标准时保持原始格式

        for vc in value_cols:
            val = row_data[vc]
            if not pd.isna(val):
                try:
                    rows.append(
                        {
                            "date": date_str,
                            "product": product,
                            "category": category,
                            "value": float(val),
                            "unit": None,
                        }
                    )
                except (ValueError, TypeError):
                    continue

    return rows


def _insert_cepea_precos(conn: sqlite3.Connection, rows: list[dict]) -> int:
    """向 cepea_precos 统一表插入行（UPSERT by date+product）。"""
    count = 0
    for row in rows:
        try:
            conn.execute(
                """INSERT INTO cepea_precos (date, product, category, value, unit)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(date, product) DO UPDATE SET
                    category=excluded.category,
                    value=excluded.value,
                    unit=excluded.unit""",
                (row["date"], row["product"], row["category"], row["value"], row.get("unit")),
            )
            count += 1
        except Exception:
            logger.debug("CEPEA insert skipped for row: %s", row, exc_info=True)
    conn.commit()
    return count


def _migrate_cepea_precos(conn: sqlite3.Connection) -> None:
    """将旧表 cepea_cattle_price 的数据迁移到 cepea_precos。"""
    cur = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='cepea_cattle_price'")
    if not cur.fetchone():
        return

    # 检查 cepea_precos 是否已有活牛价格数据
    cur2 = conn.execute("SELECT COUNT(*) FROM cepea_precos WHERE product='Boi Gordo'")
    if cur2.fetchone()[0] > 0:
        logger.info("CEPEA migration: cepea_precos already has Boi Gordo data, skip")
        return

    # 从旧表迁移
    try:
        conn.execute("""
            INSERT OR IGNORE INTO cepea_precos (date, product, category, value, unit)
            SELECT date, 'Boi Gordo', 'cattle',
                   COALESCE(value, value_0, value_1, value_2),
                   'BRL/@'
            FROM cepea_cattle_price
            WHERE date IS NOT NULL
        """)
        migrated = conn.total_changes
        conn.commit()
        logger.info("CEPEA migration: %d rows from cepea_cattle_price → cepea_precos", migrated)
    except Exception as exc:
        logger.warning("CEPEA migration: %s", exc)


# ━━━ B3 活牛期货采集 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# Investing.com 期货 instrument ID（BGIc1 = B3 活牛期货连续合约 #1）
# BGIc1 = 964528 (主流近月合约), BGIc2 = 964528/下一个, BGIc3 = ...
# 连续合约会自动换月，无需手动追踪具体月份合约
_INVESTING_BGIc1_INSTRUMENT_ID = 964528
_INVESTING_API_BASE = "https://api.investing.com/api/financialdata/historical"
_INVESTING_DOMAIN = "https://www.investing.com"

# curl_cffi impersonate 列表 — Investing.com 反爬严格，必须用真实浏览器 TLS 指纹
_INVESTING_IMPERSONATE_OPTIONS = ["chrome", "safari", "firefox", "edge99", "edge101"]

# Investing.com API 单次返回上限约 5000 行，2 年数据约 500 条，单次请求足够
_INVESTING_DEFAULT_LOOKBACK_DAYS = 730  # ~2 年
_INVESTING_INCREMENTAL_LOOKBACK_DAYS = 14  # 增量模式只看最近 14 天（覆盖滚动后新数据）


def _build_investing_headers() -> dict[str, str]:
    """构造 Investing.com API 请求 headers。

    关键字段：
    - Domain-Id: www（Investing.com 强制要求）
    - Origin / Referer: 必须指向 www.investing.com
    - Sec-Fetch-*: 现代浏览器指纹
    """
    return {
        "Accept": "*/*",
        "Accept-Encoding": "gzip, deflate, br, zstd",
        "Accept-Language": "en-US,en;q=0.8",
        "Domain-Id": "www",
        "Origin": _INVESTING_DOMAIN,
        "Referer": f"{_INVESTING_DOMAIN}/",
        "Sec-Ch-Ua": '"Brave";v="137", "Chromium";v="137", "Not/A)Brand";v="24"',
        "Sec-Ch-Ua-Mobile": "?0",
        "Sec-Ch-Ua-Platform": '"Windows"',
        "Sec-Fetch-Dest": "empty",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Site": "same-site",
        "Sec-Gpc": "1",
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36"
        ),
    }


async def _fetch_investing_bgi_continuous(
    instrument_id: int = _INVESTING_BGIc1_INSTRUMENT_ID,
    start_date: str = "",
    end_date: str = "",
) -> tuple[bool, list[dict], str]:
    """从 Investing.com 拉取 BGI 连续合约历史数据。

    Args:
        instrument_id: Investing.com instrument id（默认 964528 = BGIc1）
        start_date: 起始日期 (YYYY-MM-DD)，空字符串 = 默认回溯
        end_date: 截止日期 (YYYY-MM-DD)，空字符串 = 今天

    Returns:
        (success, records, error_message)
        - success: True/False
        - records: API 返回的逐日数据列表（API 已按 ASC 排序）
        - error_message: 失败时的错误描述
    """
    from datetime import datetime as dt

    try:
        from curl_cffi.requests import AsyncSession
    except ImportError:
        return False, [], "curl_cffi not installed"

    if not end_date:
        end_date = dt.now().strftime("%Y-%m-%d")
    if not start_date:
        start_date = (
            dt.now() - pd.Timedelta(days=_INVESTING_DEFAULT_LOOKBACK_DAYS)
        ).strftime("%Y-%m-%d")

    params = {
        "start-date": start_date,
        "end-date": end_date,
        "time-frame": "Daily",
        "add-missing-rows": "false",
    }
    url = f"{_INVESTING_API_BASE}/{instrument_id}"

    # 随机选 impersonate，分散指纹特征
    impersonate = __import__("random").choice(_INVESTING_IMPERSONATE_OPTIONS)

    try:
        async with AsyncSession() as session:
            # 先访问首页获取 session cookies
            try:
                await session.get(
                    _INVESTING_DOMAIN,
                    impersonate=impersonate,
                    headers=_build_investing_headers(),
                    timeout=15,
                )
            except Exception:
                pass  # 首页失败不阻塞 API

            # 真实数据请求
            resp = await session.get(
                url,
                params=params,
                impersonate=impersonate,
                headers=_build_investing_headers(),
                timeout=30,
            )

        if resp.status_code != 200:
            return False, [], f"HTTP {resp.status_code}: {resp.text[:200]}"

        data = resp.json()
        if not isinstance(data, dict) or "data" not in data:
            return False, [], f"Unexpected response shape: keys={list(data.keys()) if isinstance(data, dict) else type(data)}"

        records = data.get("data") or []
        return True, records, ""
    except Exception as exc:
        return False, [], f"{type(exc).__name__}: {exc}"


async def fetch_brazil_b3_futures(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 Investing.com 采集 B3 活牛期货（BGIc1）连续合约日度 OHLCV 数据。

    策略（Cody 审查 #6 — BGI=F 退市 + Investing.com 替代方案）：
    - Yahoo Finance 已下架 B3 活牛期货（2026 年中起）
    - 改用 Investing.com 公开 API 的 BGIc1 连续合约
    - 连续合约自动换月：Investing.com 在主合约到期前自动切换到下一活跃合约
    - 无需手动追踪具体 BGI{G/M/Q/V/X}{yy} 月份合约

    数据字段（Investing.com 提供）：
    - open, high, low, close（settlement）, volume（contracts）
    - 缺失字段：traded_contracts, open_interest, settlement_price, previous_settlement
      → 写入时这些列保持 NULL

    写入表：cattle_brazil.db / b3_bgi_futures
    - 主键约束：UNIQUE(refdate, symbol)
    - 历史 BGI{xx} 具体合约数据保留，向后兼容

    Args:
        source_db_path: 源 DB 路径（cattle_brazil.db）
        full_refresh: 是否全量刷新（取 2 年历史）；否则增量（最近 14 天）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    from datetime import datetime as dt, timedelta

    SYMBOL = "BGIc1"

    # 决定日期范围
    if full_refresh:
        end_dt = dt.now()
        start_dt = end_dt - timedelta(days=_INVESTING_DEFAULT_LOOKBACK_DAYS)
    else:
        end_dt = dt.now()
        start_dt = end_dt - timedelta(days=_INVESTING_INCREMENTAL_LOOKBACK_DAYS)

    start_str = start_dt.strftime("%Y-%m-%d")
    end_str = end_dt.strftime("%Y-%m-%d")
    logger.info(
        "B3 BGIc1 (Investing.com continuous contract): fetching %s → %s (full_refresh=%s)",
        start_str, end_str, full_refresh,
    )

    # 检查依赖
    try:
        import curl_cffi  # noqa: F401
    except ImportError:
        logger.warning("B3 BGIc1: curl_cffi not installed, skipping")
        return {"inserted": 0, "skipped": 0, "errors": 0}

    # 拉取数据
    success, records, err_msg = await _fetch_investing_bgi_continuous(
        _INVESTING_BGIc1_INSTRUMENT_ID,
        start_date=start_str,
        end_date=end_str,
    )

    if not success:
        logger.warning("B3 BGIc1: Investing.com fetch failed: %s", err_msg)
        return {"inserted": 0, "skipped": 0, "errors": 1}

    if not records:
        logger.warning("B3 BGIc1: Investing.com returned 0 records for %s → %s", start_str, end_str)
        return {"inserted": 0, "skipped": 0, "errors": 0}

    logger.info("B3 BGIc1: Investing.com returned %d daily bars", len(records))

    # 写入 DB
    conn = connect(source_db_path)
    conn.execute("PRAGMA foreign_keys=ON")
    total_inserted = 0
    insert_errors = 0

    try:
        for r in records:
            try:
                # Investing.com rowDateTimestamp: "2026-07-31T00:00:00Z" → "2026-07-31"
                iso_date = r["rowDateTimestamp"][:10]
                close_raw = float(r["last_closeRaw"])
                open_raw = float(r["last_openRaw"])
                high_raw = float(r["last_maxRaw"])
                low_raw = float(r["last_minRaw"])
                vol_raw = int(r.get("volumeRaw") or 0)

                # UPSERT — 兼容现有 b3_bgi_futures 表结构
                cur = conn.execute(
                    """INSERT INTO b3_bgi_futures (refdate, symbol, open, high, low, close, volume)
                       VALUES (?, ?, ?, ?, ?, ?, ?)
                       ON CONFLICT(refdate, symbol) DO UPDATE SET
                           open=excluded.open,
                           high=excluded.high,
                           low=excluded.low,
                           close=excluded.close,
                           volume=excluded.volume""",
                    (iso_date, SYMBOL, open_raw, high_raw, low_raw, close_raw, vol_raw),
                )
                if cur.rowcount > 0:
                    total_inserted += 1
            except Exception as exc:
                insert_errors += 1
                logger.debug("B3 BGIc1: insert skipped for date=%s: %s", r.get("rowDate"), exc)

        conn.commit()
    finally:
        conn.close()

    # 写 fetch_state（标记完成）
    try:
        conn2 = connect(source_db_path)
        try:
            conn2.execute(
                """INSERT OR REPLACE INTO fetch_state
                   (source, dataset, slice_key, completed, row_count, updated_at, last_data_date)
                   VALUES (?, ?, ?, 1, ?, datetime('now'), ?)""",
                ("brazil_cepea", "b3_bgi_futures_continuous", "latest",
                 total_inserted, end_str),
            )
            conn2.commit()
        finally:
            conn2.close()
    except Exception:
        logger.debug("B3 BGIc1: fetch_state write failed", exc_info=True)

    logger.info(
        "B3 BGIc1: done — %d inserted/updated, %d errors",
        total_inserted, insert_errors,
    )
    return {
        "inserted": total_inserted,
        "skipped": 0,
        "errors": 0 if insert_errors == 0 else 1,
    }
