"""USDA FAS GATS (Global Agricultural Trade System) 数据下载适配器。

数据来源：
- 主: USDA FAS GATS API (需要 API Key): https://apps.fas.usda.gov/OpenData/api/gats/
- 降级: UN Comtrade API (公开, 速率限制): https://comtradeapi.un.org/public/v1/preview/

GATS/Comtrade 提供全球农产品贸易的海关数据：
- 按 HS 编码、国家、月度/年度聚合
- 覆盖牛肉(HS 0201/0202)、活牛(HS 0102)、杂碎(HS 0206)等

写入 cattle_usa.db 的 fas_gats_beef_trade 表。
"""

from __future__ import annotations

import json
import logging
import os as _os
import sqlite3
from pathlib import Path
from typing import Any

import aiohttp

logger = logging.getLogger(__name__)

# ━━━ 配置 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# USDA FAS API 基础 URL
FAS_API_BASE: str = "https://apps.fas.usda.gov/OpenData/api"

# UN Comtrade 公开 API（降级方案，无需 API Key）
# 格式: public/v1/preview/C/A/HS?reporterCode={M49}&partnerCode={M49}&cmdCode={HS}&flowCode=X&period={YYYY}
COMTRADE_API_BASE: str = "https://comtradeapi.un.org/public/v1/preview"

# ISO2 → UN M49 数字代码映射（牛肉主要贸易国）
_ISO2_TO_M49: dict[str, int] = {
    "AR": 32,   # Argentina
    "AU": 36,   # Australia
    "BR": 76,   # Brazil
    "CA": 124,  # Canada
    "CHN": 156, # China
    "EU": 918,  # European Union (aggregate)
    "JP": 392,  # Japan
    "KR": 410,  # Korea
    "MX": 484,  # Mexico
    "NZ": 554,  # New Zealand
    "US": 842,  # United States
    "UY": 858,  # Uruguay
    "IN": 356,  # India
    "ZA": 710,  # South Africa
    "PY": 600,  # Paraguay
    "RU": 643,  # Russia
    "CL": 152,  # Chile
    "IL": 376,  # Israel
    "VN": 704,  # Vietnam
    "MY": 458,  # Malaysia
    "EG": 818,  # Egypt
    "ID": 360,  # Indonesia
    "SA": 682,  # Saudi Arabia
    "AE": 784,  # UAE
    "KW": 414,  # Kuwait
    "QA": 634,  # Qatar
}

# 牛肉产业链 HS 编码
BEEF_HS_CODES: dict[str, str] = {
    "0102": "Live Cattle (活牛)",
    "0201": "Beef Fresh/Chilled (鲜冷牛肉)",
    "0202": "Beef Frozen (冷冻牛肉)",
    "0206": "Edible Offal (牛杂碎)",
    "1602": "Prepared Beef (牛肉制品)",
    "4101": "Raw Hides (生牛皮)",
}

# 关注的主要牛肉贸易流向（出口国 → 进口国）
BEEF_TRADE_FLOWS: list[tuple[str, str]] = [
    # 对华出口
    ("BR", "CHN"),  # 巴西→中国
    ("AR", "CHN"),  # 阿根廷→中国
    ("AU", "CHN"),  # 澳大利亚→中国
    ("US", "CHN"),  # 美国→中国
    ("NZ", "CHN"),  # 新西兰→中国
    ("UY", "CHN"),  # 乌拉圭→中国
    # 对美出口
    ("AU", "US"),   # 澳大利亚→美国
    ("NZ", "US"),   # 新西兰→美国
    ("CA", "US"),   # 加拿大→美国
    ("MX", "US"),   # 墨西哥→美国
    # 其他主要流向
    ("BR", "US"),   # 巴西→美国
    ("AR", "EU"),   # 阿根廷→EU
    ("AU", "JP"),   # 澳大利亚→日本
    ("US", "JP"),   # 美国→日本
    ("AU", "KR"),   # 澳大利亚→韩国
    ("US", "KR"),   # 美国→韩国
]

# ━━━ DDL ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_FAS_GATS_DDL: str = """
CREATE TABLE IF NOT EXISTS fas_gats_beef_trade (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    reporter_code TEXT NOT NULL,
    partner_code TEXT NOT NULL,
    hs_code TEXT NOT NULL,
    hs_desc TEXT NOT NULL,
    flow TEXT NOT NULL DEFAULT 'export',
    value_usd REAL,
    quantity_kg REAL,
    quantity_unit TEXT DEFAULT 'KG',
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, reporter_code, partner_code, hs_code, flow)
)
"""


# ━━━ 主函数 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def fetch_fas_gats(source_db_path: str, full_refresh: bool = False) -> dict[str, int]:
    """从 USDA FAS GATS 或 UN Comtrade 拉取牛肉贸易数据并写入源 DB。

    策略：
    1. 优先使用 USDA_FAS_API_KEY（需在 .env.local 中设置）
    2. 无 key 时降级到 UN Comtrade 公开 API
    3. 两者都不可用时返回 errors

    Args:
        source_db_path: 源 DB 路径（cattle_usa.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import _load_env

    _load_env()

    db_path = Path(source_db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    total_inserted: int = 0
    total_skipped: int = 0
    total_errors: int = 0

    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")

    try:
        conn.execute(_FAS_GATS_DDL)
        conn.commit()

        api_key = _os.environ.get("USDA_FAS_API_KEY")
        proxy_url: str | None = _os.environ.get("PROXY_HTTP") or _os.environ.get("HTTP_PROXY") or None

        timeout = aiohttp.ClientTimeout(total=120)
        headers: dict[str, str] = {
            "User-Agent": "cattle-global/1.0",
            "Accept": "application/json",
        }

        async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
            if api_key:
                # 方案1: USDA FAS GATS API
                headers["X-API-Key"] = api_key
                for reporter, partner in BEEF_TRADE_FLOWS:
                    for hs_code, hs_desc in BEEF_HS_CODES.items():
                        try:
                            inserted, skipped, errors = await _fetch_fas_single_flow(
                                session=session,
                                reporter=reporter,
                                partner=partner,
                                hs_code=hs_code,
                                hs_desc=hs_desc,
                                conn=conn,
                            )
                            total_inserted += inserted
                            total_skipped += skipped
                            total_errors += errors
                        except Exception as exc:
                            logger.warning("GATS %s→%s HS%s: %s", reporter, partner, hs_code, exc)
                            total_errors += 1
            else:
                # 方案2: UN Comtrade 公开 API 降级
                logger.info("FAS GATS: no API key, falling back to UN Comtrade")
                for reporter, partner in BEEF_TRADE_FLOWS:
                    for hs_code, hs_desc in BEEF_HS_CODES.items():
                        try:
                            inserted, skipped, errors = await _fetch_comtrade_flow(
                                session=session,
                                reporter=reporter,
                                partner=partner,
                                hs_code=hs_code,
                                hs_desc=hs_desc,
                                conn=conn,
                                proxy_url=proxy_url,
                            )
                            total_inserted += inserted
                            total_skipped += skipped
                            total_errors += errors
                        except Exception as exc:
                            logger.debug("Comtrade %s→%s HS%s: %s", reporter, partner, hs_code, exc)
                            total_errors += 1

    finally:
        conn.close()

    logger.info(
        "FAS GATS fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted, total_skipped, total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


# ━━━ FAS GATS API 单流向拉取（需要 API Key）━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def _fetch_fas_single_flow(
    session: aiohttp.ClientSession,
    reporter: str,
    partner: str,
    hs_code: str,
    hs_desc: str,
    conn: sqlite3.Connection,
) -> tuple[int, int, int]:
    """通过 USDA FAS GATS API 拉取单个贸易流向数据。"""
    url = f"{FAS_API_BASE}/gats/exports"
    params: dict[str, str] = {
        "commodityCode": hs_code,
        "reporterCode": reporter,
        "partnerCode": partner,
        "year": "2024",
    }

    async with session.get(url, params=params) as resp:
        if resp.status in (401, 403):
            logger.debug("GATS %s→%s HS%s: auth required (HTTP %d)", reporter, partner, hs_code, resp.status)
            return 0, 0, 0
        if resp.status != 200:
            logger.debug("GATS %s→%s HS%s: HTTP %d", reporter, partner, hs_code, resp.status)
            return 0, 0, 1

        data: dict[str, Any] = await resp.json()

    return _insert_trade_records(conn, data, reporter, partner, hs_code, hs_desc)


# ━━━ UN Comtrade 公开 API 降级 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def _fetch_comtrade_flow(
    session: aiohttp.ClientSession,
    reporter: str,
    partner: str,
    hs_code: str,
    hs_desc: str,
    conn: sqlite3.Connection,
    proxy_url: str | None = None,
) -> tuple[int, int, int]:
    """通过 UN Comtrade 公开 API 拉取贸易数据（降级方案）。

    API 文档: https://comtradeapi.un.org/public/v1/preview/
    使用 M49 数字代码，格式: /C/A/HS?reporterCode={M49}&partnerCode={M49}&cmdCode={HS}&flowCode=X&period={YYYY}
    速率限制: ~500 req/day (preview, 无 key)
    """
    reporter_m49 = _ISO2_TO_M49.get(reporter)
    partner_m49 = _ISO2_TO_M49.get(partner)
    if not reporter_m49 or not partner_m49:
        logger.debug("Comtrade: unknown ISO2 code %s or %s", reporter, partner)
        return 0, 0, 1

    url = f"{COMTRADE_API_BASE}/C/A/HS"
    params: dict[str, Any] = {
        "reporterCode": str(reporter_m49),
        "partnerCode": str(partner_m49),
        "cmdCode": hs_code,
        "flowCode": "X",
        "period": "2024",
    }

    try:
        async with session.get(url, params=params, proxy=proxy_url) as resp:
            if resp.status == 429:
                logger.warning("Comtrade rate limit hit, pausing...")
                import asyncio
                await asyncio.sleep(5)
                return 0, 0, 1
            if resp.status != 200:
                logger.debug("Comtrade %s→%s HS%s: HTTP %d", reporter, partner, hs_code, resp.status)
                return 0, 0, 1

            raw_text = await resp.text()
            data: dict[str, Any] = json.loads(raw_text)

        return _insert_comtrade_records(conn, data, reporter, partner, hs_code, hs_desc)

    except (aiohttp.ClientError, json.JSONDecodeError) as exc:
        logger.debug("Comtrade %s→%s HS%s: HTTP error: %s", reporter, partner, hs_code, exc)
        return 0, 0, 1


# ━━━ 数据插入（共享）━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _insert_trade_records(
    conn: sqlite3.Connection,
    data: dict[str, Any],
    reporter: str,
    partner: str,
    hs_code: str,
    hs_desc: str,
) -> tuple[int, int, int]:
    """从 GATS API 响应提取记录并插入 DB。"""
    inserted: int = 0
    skipped: int = 0
    errors: int = 0

    records = data.get("data", data.get("results", []))
    if not isinstance(records, list):
        records = []

    for record in records:
        date_str = _safe_str(record.get("period", record.get("date", "")))
        if not date_str:
            continue
        value_usd = _safe_float(record.get("value", record.get("valueUSD")))
        qty_kg = _safe_float(record.get("quantity", record.get("qtyKG")))

        try:
            conn.execute(
                """
                INSERT INTO fas_gats_beef_trade
                    (date, reporter_code, partner_code, hs_code, hs_desc, flow, value_usd, quantity_kg)
                VALUES (?, ?, ?, ?, ?, 'export', ?, ?)
                ON CONFLICT(date, reporter_code, partner_code, hs_code, flow) DO UPDATE SET
                    value_usd=excluded.value_usd,
                    quantity_kg=excluded.quantity_kg
                """,
                (date_str, reporter, partner, hs_code, hs_desc, value_usd, qty_kg),
            )
            inserted += 1
        except sqlite3.IntegrityError:
            skipped += 1
        except Exception as exc:
            logger.debug("GATS insert error: %s", exc)
            errors += 1

    conn.commit()
    return inserted, skipped, errors


def _insert_comtrade_records(
    conn: sqlite3.Connection,
    data: dict[str, Any],
    reporter: str,
    partner: str,
    hs_code: str,
    hs_desc: str,
) -> tuple[int, int, int]:
    """从 UN Comtrade preview API 响应提取记录并插入 DB。

    Preview API 响应格式:
    {"data": [{"period": "2024", "cmdCode": "0201", "primaryValue": 123456, "netWgt": 78901, ...}]}
    """
    inserted: int = 0
    skipped: int = 0
    errors: int = 0

    records = data.get("data", [])
    if not isinstance(records, list):
        return 0, 0, 0

    for record in records:
        year = record.get("period", record.get("refYear", ""))
        if not year:
            continue
        date_str = f"{year}-01-01"
        value_usd = _safe_float(record.get("primaryValue"))
        qty_kg = _safe_float(record.get("netWgt"))

        try:
            conn.execute(
                """
                INSERT INTO fas_gats_beef_trade
                    (date, reporter_code, partner_code, hs_code, hs_desc, flow, value_usd, quantity_kg)
                VALUES (?, ?, ?, ?, ?, 'export', ?, ?)
                ON CONFLICT(date, reporter_code, partner_code, hs_code, flow) DO UPDATE SET
                    value_usd=excluded.value_usd,
                    quantity_kg=excluded.quantity_kg
                """,
                (date_str, reporter, partner, hs_code, hs_desc, value_usd, qty_kg),
            )
            inserted += 1
        except sqlite3.IntegrityError:
            skipped += 1
        except Exception as exc:
            logger.debug("Comtrade insert error: %s", exc)
            errors += 1

    conn.commit()
    return inserted, skipped, errors


# ━━━ 辅助函数 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _safe_str(val: Any) -> str:
    if val is None:
        return ""
    return str(val).strip()


def _safe_float(val: Any) -> float | None:
    if val is None:
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None
