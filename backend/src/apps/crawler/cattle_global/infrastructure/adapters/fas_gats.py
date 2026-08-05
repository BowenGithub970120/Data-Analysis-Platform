"""USDA FAS GATS (Global Agricultural Trade System) 数据下载适配器。

数据来源：
- 主: USDA FAS GATS API (需要 API Key): https://apps.fas.usda.gov/OpenData/api/gats/
- 降级: UN Comtrade API (公开, 速率限制): https://comtradeapi.un.org/public/v1/preview/

写入 cattle_usa.db 的 fas_gats_beef_trade 表。

v2 全量采集（2026-08-05 重构）：
- 去掉 BEEF_TRADE_FLOWS 硬编码配对，改为 reporter 维度全 partner 采集
- 覆盖 TARGETS 14 国 × 6 个牛肉 HS 编码 × 出口/进口双向 × 2000~当前年
- 表结构增加 reporter_name / partner_name_en / partner_name_cn 列，供桑基图节点显示
- 引入 fetch_state 断点续传（按 国×HS×流向×年 分片），中断后可重跑
"""

from __future__ import annotations

import asyncio
import json
import logging
import os as _os
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.comtrade_adapter import (
    PARTNER_CODE_TO_EN,
    PARTNER_CN,
    TARGETS,
)
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import HttpClient
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
    should_skip_api_call,
)

logger = logging.getLogger(__name__)

SOURCE = "fas_gats"

# ━━━ 配置 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# USDA FAS API 基础 URL
FAS_API_BASE: str = "https://apps.fas.usda.gov/OpenData/api"

# UN Comtrade 公开 API（降级方案，无需 API Key）
# 不带 partnerCode 参数 → 返回该 reporter 的所有 partner 明细
COMTRADE_API_BASE: str = "https://comtradeapi.un.org/public/v1/preview/C/A/HS"

# ISO2 → UN M49 数字代码映射（USDA FAS API 路径使用 ISO2 代码）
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

# M49 → ISO2 反向映射（USDA FAS API 路径用）
_M49_TO_ISO2: dict[int, str] = {v: k for k, v in _ISO2_TO_M49.items()}

# 牛肉产业链 HS 编码（聚焦牛肉产业链，与 v1 一致）
BEEF_HS_CODES: dict[str, str] = {
    "0102": "Live Cattle (活牛)",
    "0201": "Beef Fresh/Chilled (鲜冷牛肉)",
    "0202": "Beef Frozen (冷冻牛肉)",
    "0206": "Edible Offal (牛杂碎)",
    "1602": "Prepared Beef (牛肉制品)",
    "4101": "Raw Hides (生牛皮)",
}

# 全量采集起始年份（Comtrade preview API 历史数据自 2000 年起完整）
_MIN_YEAR: int = 2000

# 请求间隔（秒）：Comtrade preview 无 key 限流宽松，1.5s 足够（by_partner 已验证）
_REQUEST_DELAY_SEC: float = 1.5

# ━━━ DDL ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_FAS_GATS_DDL: str = """
CREATE TABLE IF NOT EXISTS fas_gats_beef_trade (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    reporter_code TEXT NOT NULL,
    reporter_name TEXT DEFAULT '',
    partner_code TEXT NOT NULL,
    partner_name_en TEXT DEFAULT '',
    partner_name_cn TEXT DEFAULT '',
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

# v2 新增列（存量表迁移用）
_NEW_COLUMNS: dict[str, str] = {
    "reporter_name": "TEXT DEFAULT ''",
    "partner_name_en": "TEXT DEFAULT ''",
    "partner_name_cn": "TEXT DEFAULT ''",
}


def _migrate_schema(conn: sqlite3.Connection) -> None:
    """CREATE TABLE IF NOT EXISTS + ALTER TABLE 补列，兼容 v1 存量表。"""
    conn.execute(_FAS_GATS_DDL)
    existing = {
        row[1]
        for row in conn.execute("PRAGMA table_info(fas_gats_beef_trade)").fetchall()
    }
    for col, ddl in _NEW_COLUMNS.items():
        if col not in existing:
            conn.execute(f"ALTER TABLE fas_gats_beef_trade ADD COLUMN {col} {ddl}")
            logger.info("FAS GATS: added column %s", col)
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
    conn.commit()


# ━━━ 主函数 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def fetch_fas_gats(source_db_path: str, full_refresh: bool = False) -> dict[str, int]:
    """从 USDA FAS GATS 或 UN Comtrade 拉取牛肉贸易数据（全量，v2）并写入源 DB。

    策略：
    1. 优先使用 USDA_FAS_API_KEY（需在 .env.local 中设置）→ FAS API 全量（reporter 维度，不带 partnerCode）
    2. API Key 无效（401/403）或无 key 时降级到 UN Comtrade 公开 API（全 partner 明细）
    3. 两者都不可用时返回 errors

    Args:
        source_db_path: 源 DB 路径（cattle_usa.db）
        full_refresh: True 时清空旧表并重采 2000~当前年全量；False 增量补齐 last_year~当前年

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
    conn.execute("PRAGMA synchronous=OFF")

    try:
        _migrate_schema(conn)

        # 增量检查：12h 间隔跳过
        if not full_refresh:
            if should_skip_api_call(conn, SOURCE, min_interval_hours=12):
                logger.info("FAS GATS: skipped — within 12h interval")
                return {"inserted": 0, "skipped": 1, "errors": 0}

        # ── 确定请求年份（v2：全量从 _MIN_YEAR 起，不再硬编码当年）──
        current_year = datetime.now().year
        if full_refresh:
            request_years: list[int] = list(range(_MIN_YEAR, current_year + 1))
        else:
            last_trade_date = get_last_date(conn, "fas_gats_beef_trade", "date")
            if last_trade_date:
                try:
                    last_year_val = int(str(last_trade_date)[:4])
                except (ValueError, TypeError):
                    last_year_val = current_year
            else:
                last_year_val = _MIN_YEAR - 1
            request_years = list(range(max(last_year_val, _MIN_YEAR), current_year + 1))

        if full_refresh:
            # 全量重采前清空旧表（v1 遗留的 ISO2 编码数据与新 M49+名称体系不兼容）
            conn.execute("DELETE FROM fas_gats_beef_trade")
            conn.execute("DELETE FROM fetch_state WHERE source=?", (SOURCE,))
            conn.commit()
            logger.info("FAS GATS: full_refresh — cleared table, years=%d..%d", _MIN_YEAR, current_year)

        api_key = _os.environ.get("USDA_FAS_API_KEY")
        proxy_url: str | None = _os.environ.get("PROXY_HTTP") or _os.environ.get("HTTP_PROXY") or None

        # 验证 FAS API Key 是否有效
        use_comtrade: bool = True
        if api_key:
            use_comtrade = not await _test_fas_api_key(api_key, proxy_url)
            if use_comtrade:
                logger.warning("FAS GATS: API key invalid (403), falling back to UN Comtrade")
            else:
                logger.info("FAS GATS: API key valid, using USDA FAS GATS API")
        else:
            logger.info("FAS GATS: no API key, using UN Comtrade (full partner)")

        client = HttpClient(delay=_REQUEST_DELAY_SEC, max_retries=5, timeout=60)

        if not use_comtrade and api_key:
            # 方案1: USDA FAS GATS API（reporter 维度全量，逐 HS × 年）
            for m49, name in TARGETS:
                iso2 = _M49_TO_ISO2.get(m49)
                if not iso2:
                    logger.debug("FAS GATS: no ISO2 for M49 %s (%s), skipped FAS API", m49, name)
                    continue
                for hs_code, hs_desc in BEEF_HS_CODES.items():
                    for year in request_years:
                        sid = f"{iso2}_{hs_code}_{year}"
                        if _slice_done(conn, SOURCE, sid):
                            total_skipped += 1
                            continue
                        try:
                            inserted, skipped, errors = await _fetch_fas_reporter(
                                client=client,
                                reporter=iso2,
                                hs_code=hs_code,
                                hs_desc=hs_desc,
                                conn=conn,
                                year=str(year),
                                reporter_m49=str(m49),
                                reporter_name=name,
                            )
                            total_inserted += inserted
                            total_skipped += skipped
                            total_errors += errors
                            if errors == 0:
                                _mark_slice(conn, SOURCE, sid, inserted)
                        except Exception as exc:
                            logger.warning("GATS %s HS%s Y%s: %s", iso2, hs_code, year, exc)
                            total_errors += 1
        else:
            # 方案2: UN Comtrade 公开 API 全量降级（reporter 维度全 partner，X/M 双向）
            for m49, name in TARGETS:
                for hs_code, hs_desc in BEEF_HS_CODES.items():
                    for flow in ("X", "M"):
                        for year in request_years:
                            sid = f"{m49}_{hs_code}_{flow}_{year}"
                            if _slice_done(conn, SOURCE, sid):
                                total_skipped += 1
                                continue
                            try:
                                inserted, skipped, errors = await _fetch_comtrade_reporter(
                                    client=client,
                                    reporter_m49=str(m49),
                                    reporter_name=name,
                                    hs_code=hs_code,
                                    hs_desc=hs_desc,
                                    conn=conn,
                                    flow=flow,
                                    year=year,
                                )
                                total_inserted += inserted
                                total_skipped += skipped
                                total_errors += errors
                                if errors == 0:
                                    _mark_slice(conn, SOURCE, sid, inserted)
                            except Exception as exc:
                                logger.warning("Comtrade %s %s HS%s %s Y%s: %s", name, flow, hs_code, year, exc)
                                total_errors += 1

        # 记录获取元数据
        try:
            last_date = get_last_date(conn, "fas_gats_beef_trade", "date")
            cur = conn.execute("SELECT COUNT(*) FROM fas_gats_beef_trade")
            row_count = cur.fetchone()[0]
            record_fetch_meta(conn, SOURCE, last_date=last_date, row_count=row_count)
        except Exception as exc:
            logger.debug("FAS GATS: record_fetch_meta error: %s", exc)

    finally:
        conn.close()

    logger.info(
        "FAS GATS fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted, total_skipped, total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


async def _test_fas_api_key(api_key: str, proxy_url: str | None = None) -> bool:
    """验证 USDA FAS API Key 是否有效。

    4xx（401/403）→ Key 无效；网络错误 → 保守返回 True 让正式请求重试。
    """
    url = f"{FAS_API_BASE}/gats/exports"
    params = {
        "commodityCode": "0201",
        "reporterCode": "BR",
        "partnerCode": "CHN",
        "year": str(datetime.now().year),
    }
    client = HttpClient(timeout=15, extra_headers={"X-API-Key": api_key}, proxy=proxy_url)
    try:
        await client.get_text(url, params=params)
        return True
    except ValueError as e:
        logger.warning("FAS API key test failed: %s", e)
        return False
    except Exception as e:
        logger.warning("FAS API key test error: %s", e)
        # 网络错误时保守返回 True，让正式请求重试
        return True


# ━━━ FAS GATS API 单 reporter 拉取（需要 API Key）━━━━━━━━━━━━━━━━━━━━━━━━━


async def _fetch_fas_reporter(
    client: HttpClient,
    reporter: str,
    hs_code: str,
    hs_desc: str,
    conn: sqlite3.Connection,
    year: str,
    reporter_m49: str,
    reporter_name: str,
) -> tuple[int, int, int]:
    """通过 USDA FAS GATS API 拉取单个 reporter 全部 partner 数据（不带 partnerCode）。"""
    url = f"{FAS_API_BASE}/gats/exports"
    params: dict[str, str] = {
        "commodityCode": hs_code,
        "reporterCode": reporter,
        "year": year,
    }
    text = await client.get_text(url, params=params)
    data: dict[str, Any] = json.loads(text)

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
        partner_code = _safe_str(record.get("partnerCode", record.get("partner")))
        if not partner_code:
            continue
        try:
            conn.execute(
                """
                INSERT INTO fas_gats_beef_trade
                    (date, reporter_code, reporter_name, partner_code,
                     partner_name_en, partner_name_cn, hs_code, hs_desc, flow, value_usd, quantity_kg)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'export', ?, ?)
                ON CONFLICT(date, reporter_code, partner_code, hs_code, flow) DO UPDATE SET
                    value_usd=excluded.value_usd,
                    quantity_kg=excluded.quantity_kg
                """,
                (date_str, reporter, reporter_name, partner_code,
                 partner_code, partner_code, hs_code, hs_desc, value_usd, qty_kg),
            )
            inserted += 1
        except sqlite3.IntegrityError:
            skipped += 1
        except Exception as exc:
            logger.debug("GATS insert error: %s", exc)
            errors += 1

    conn.commit()
    return inserted, skipped, errors


# ━━━ UN Comtrade 公开 API 降级（全量）━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def _fetch_comtrade_reporter(
    client: HttpClient,
    reporter_m49: str,
    reporter_name: str,
    hs_code: str,
    hs_desc: str,
    conn: sqlite3.Connection,
    flow: str,
    year: int,
) -> tuple[int, int, int]:
    """通过 UN Comtrade preview API 拉取单个 reporter 的全部 partner 数据。

    不带 partnerCode 参数 → 返回该 reporter 当年该 HS 该流向的全部 partner 明细。
    每行写入 fas_gats_beef_trade，flow 映射为 'export'/'import'。
    """
    params: dict[str, Any] = {
        "reporterCode": reporter_m49,
        "cmdCode": hs_code,
        "flowCode": flow,
        "period": str(year),
    }

    text = await client.get_text(COMTRADE_API_BASE, params=params)
    data: dict[str, Any] = json.loads(text)

    inserted: int = 0
    skipped: int = 0
    errors: int = 0
    records = data.get("data", [])
    if not isinstance(records, list):
        records = []

    for record in records:
        pcode = record.get("partnerCode", 0)
        if not pcode or pcode == 0:
            continue  # 跳过 World aggregate
        date_str = f"{year}-01-01"
        value_usd = _safe_float(record.get("primaryValue"))
        qty_kg = _safe_float(record.get("netWgt"))
        partner_en = PARTNER_CODE_TO_EN.get(pcode, f"Partner-{pcode}")
        partner_cn = PARTNER_CN.get(partner_en, partner_en)
        flow_label = "export" if flow == "X" else "import"
        try:
            conn.execute(
                """
                INSERT INTO fas_gats_beef_trade
                    (date, reporter_code, reporter_name, partner_code,
                     partner_name_en, partner_name_cn, hs_code, hs_desc, flow, value_usd, quantity_kg)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(date, reporter_code, partner_code, hs_code, flow) DO UPDATE SET
                    value_usd=excluded.value_usd,
                    quantity_kg=excluded.quantity_kg,
                    reporter_name=excluded.reporter_name,
                    partner_name_en=excluded.partner_name_en,
                    partner_name_cn=excluded.partner_name_cn
                """,
                (date_str, reporter_m49, reporter_name, str(pcode),
                 partner_en, partner_cn, hs_code, hs_desc, flow_label, value_usd, qty_kg),
            )
            inserted += 1
        except sqlite3.IntegrityError:
            skipped += 1
        except Exception as exc:
            logger.debug("Comtrade insert error: %s", exc)
            errors += 1

    conn.commit()
    return inserted, skipped, errors


# ━━━ fetch_state 断点续传 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _slice_done(conn: sqlite3.Connection, source: str, slice_key: str) -> bool:
    cur = conn.execute(
        "SELECT completed FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
        (source, SOURCE, slice_key),
    ).fetchone()
    return bool(cur and cur[0])


def _mark_slice(conn: sqlite3.Connection, source: str, slice_key: str, row_count: int) -> None:
    conn.execute(
        "INSERT INTO fetch_state(source,dataset,slice_key,completed,row_count,updated_at) "
        "VALUES(?,?,?,1,?,datetime('now')) "
        "ON CONFLICT(source,dataset,slice_key) DO UPDATE SET "
        "completed=1, row_count=?, updated_at=datetime('now')",
        (source, SOURCE, slice_key, row_count, row_count),
    )
    conn.commit()


# ━━━ 辅助函数 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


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
