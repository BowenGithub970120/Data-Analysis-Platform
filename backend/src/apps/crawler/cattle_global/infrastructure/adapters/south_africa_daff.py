"""南非 DAFF 数据下载适配器。

数据来源：
- 主: DAFF (Department of Agriculture, Forestry and Fisheries) https://www.daff.gov.za/
- 降级: UN Comtrade

写入 cattle_south_africa.db。
"""

from __future__ import annotations

import json
import logging
import os as _os
import sqlite3
from pathlib import Path
from typing import Any

import aiohttp

from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
    should_skip_api_call,
)

logger = logging.getLogger(__name__)

_SA_SLAUGHTER_DDL: str = """
CREATE TABLE IF NOT EXISTS south_africa_slaughter (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    province TEXT NOT NULL DEFAULT '',
    species TEXT NOT NULL DEFAULT 'Cattle',
    category TEXT NOT NULL DEFAULT '',
    head_count INTEGER DEFAULT 0,
    carcass_weight_kg REAL,
    source TEXT NOT NULL DEFAULT 'FAOSTAT',
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, province, species, category, source)
)
"""

_SA_EXPORTS_DDL: str = """
CREATE TABLE IF NOT EXISTS south_africa_exports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    destination TEXT NOT NULL,
    product TEXT NOT NULL DEFAULT 'Beef',
    value_zar REAL,
    quantity_kg REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, destination, product)
)
"""

_COMTRADE_BASE: str = "https://comtradeapi.un.org/public/v1/preview"

# 2026-08-24 数据治理：UN Comtrade 单年快照（exports/imports 小表）已停用。
# 全量贸易数据在 cattle_comtrade.db（comtrade_trade / comtrade_trade_by_partner），
# 各国家库不再落单年快照，避免重复存储与日期口径歧义。恢复时置 True。
_COMTRADE_SNAPSHOT_ENABLED: bool = False
_SA_PARTNERS: list[str] = ["CHN", "KWT", "ARE", "QAT", "SAU", "EUU"]

# ISO2 → UN M49
_ISO2_TO_M49: dict[str, int] = {
    "USA": 842,
    "JPN": 392,
    "KOR": 410,
    "CHN": 156,
    "CAN": 124,
    "MEX": 484,
    "BRA": 76,
    "ARG": 32,
    "AUS": 36,
    "NZL": 554,
    "PRY": 600,
    "IND": 356,
    "ZAF": 710,
    "RUS": 643,
    "CHL": 152,
    "ISR": 376,
    "VNM": 704,
    "MYS": 458,
    "EGY": 818,
    "IDN": 360,
    "SAU": 682,
    "ARE": 784,
    "KWT": 414,
    "QAT": 634,
    "EUU": 918,
}


async def fetch_south_africa(source_db_path: str, full_refresh: bool = False) -> dict[str, int]:
    from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import _load_env

    _load_env()
    proxy_url: str | None = _os.environ.get("PROXY_HTTP") or _os.environ.get("HTTP_PROXY") or None

    db_path = Path(source_db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")

    total_inserted, total_skipped, total_errors = 0, 0, 0

    try:
        conn.execute(_SA_SLAUGHTER_DDL)
        conn.execute(_SA_EXPORTS_DDL)
        conn.commit()

        # ── FAOSTAT 真实数据覆盖（替代 seed 合成数据）──
        try:
            from backend.src.apps.crawler.cattle_global.infrastructure.adapters.faostat_adapter import (
                default_cache_dir,
                ensure_qcl_zip,
                needs_faostat_sync,
                sync_faostat_cattle,
            )

            if full_refresh or needs_faostat_sync(conn, "south_africa"):
                _zip = await ensure_qcl_zip(default_cache_dir(), proxy_url)
                sync_faostat_cattle(
                    conn, str(db_path), "south_africa", _zip, slaughter_ddl=_SA_SLAUGHTER_DDL
                )
        except Exception as exc:  # noqa: BLE001
            logger.warning("South Africa FAOSTAT sync failed: %s", exc)
            total_errors += 1

        # ── 增量检查：24 小时内已获取则整体跳过 ──
        if not full_refresh:
            try:
                if should_skip_api_call(conn, "south_africa_daff", min_interval_hours=24):
                    logger.info("South Africa DAFF: skipped due to recent fetch (< 24h)")
                    return {"inserted": 0, "skipped": 1, "errors": 0}
            except Exception as exc:
                logger.debug("South Africa DAFF: should_skip_api_call error, fallback to full fetch: %s", exc)

        timeout = aiohttp.ClientTimeout(total=60)
        headers = {"User-Agent": "cattle-global/1.0", "Accept": "application/json"}

        async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
            # DAFF 页面可达性（非关键路径，仅日志记录）
            try:
                async with session.get("https://www.daff.gov.za/", proxy=proxy_url) as resp:
                    if resp.status == 200:
                        logger.info("South Africa DAFF: page accessible")
                    else:
                        logger.debug("South Africa DAFF: page returned %d (non-critical)", resp.status)
            except aiohttp.ClientError as exc:
                logger.debug("South Africa DAFF: page unreachable (non-critical, Comtrade fallback): %s", exc)

            # UN Comtrade 出口数据
            # 增量: 查询 south_africa_exports 的 MAX(date)，已有目标年份数据则跳过
            _exports_skip = False
            try:
                _exports_last_date = get_last_date(conn, "south_africa_exports", "date")
                if _exports_last_date:
                    _exports_last_year = int(_exports_last_date[:4])
                    if _exports_last_year >= int(__import__("datetime").datetime.now().year):
                        logger.info(
                            "South Africa Comtrade: exports data already up to %d, skipping",
                            _exports_last_year,
                        )
                        _exports_skip = True
            except (ValueError, TypeError, sqlite3.Error) as exc:
                logger.debug("South Africa Comtrade: incremental check failed, fallback to full fetch: %s", exc)

            if not _exports_skip and _COMTRADE_SNAPSHOT_ENABLED:
                for partner in _SA_PARTNERS:
                    for hs_code, hs_desc in [("0201", "Beef Fresh/Chilled"), ("0202", "Beef Frozen")]:
                        try:
                            ins, skp, err = await _fetch_comtrade(
                                session,
                                "ZAF",
                                partner,
                                hs_code,
                                hs_desc,
                                conn,
                                "south_africa_exports",
                                proxy_url,
                            )
                            total_inserted += ins
                            total_skipped += skp
                            total_errors += err
                        except Exception as exc:
                            logger.debug("SA Comtrade ZAF→%s: %s", partner, exc)
                            total_errors += 1

        # ── 记录获取元数据 ──
        try:
            _meta_last_date = get_last_date(conn, "south_africa_exports", "date")
            record_fetch_meta(conn, "south_africa_daff", last_date=_meta_last_date)
        except Exception as exc:
            logger.debug("South Africa DAFF: record_fetch_meta failed: %s", exc)

    finally:
        conn.close()

    logger.info(
        "South Africa fetch complete: inserted=%d, skipped=%d, errors=%d", total_inserted, total_skipped, total_errors
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


async def _fetch_comtrade(
    session: aiohttp.ClientSession,
    reporter: str,
    partner: str,
    hs_code: str,
    hs_desc: str,
    conn: sqlite3.Connection,
    table: str,
    proxy_url: str | None = None,
) -> tuple[int, int, int]:
    reporter_m49 = _ISO2_TO_M49.get(reporter)
    partner_m49 = _ISO2_TO_M49.get(partner)
    if not reporter_m49 or not partner_m49:
        return 0, 0, 1

    url = f"{_COMTRADE_BASE}/C/A/HS"
    params = {
        "reporterCode": str(reporter_m49),
        "partnerCode": str(partner_m49),
        "cmdCode": hs_code,
        "flowCode": "X",
        "period": str(__import__("datetime").datetime.now().year),
    }

    async with session.get(url, params=params, proxy=proxy_url) as resp:
        if resp.status == 429:
            import asyncio

            await asyncio.sleep(3)
            return 0, 0, 1
        if resp.status != 200:
            return 0, 0, 1
        raw_text = await resp.text()
        data = json.loads(raw_text)

    inserted, skipped, errors = 0, 0, 0
    for record in data.get("data", []) or []:
        year = record.get("period", "")
        if not year:
            continue
        try:
            conn.execute(
                f"INSERT INTO {table} (date, destination, product, value_zar, quantity_kg) "
                "VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT(date, destination, product) DO UPDATE SET "
                "value_zar=excluded.value_zar, quantity_kg=excluded.quantity_kg",
                (f"{year}-01-01", partner, hs_desc, _sfloat(record.get("primaryValue")), _sfloat(record.get("netWgt"))),
            )
            inserted += 1
        except sqlite3.IntegrityError:
            skipped += 1
        except Exception as exc:
            logger.debug("Comtrade insert: %s", exc)
            errors += 1

    conn.commit()
    return inserted, skipped, errors


def _sfloat(val: Any) -> float | None:
    try:
        return float(val) if val is not None else None
    except (TypeError, ValueError):
        return None
