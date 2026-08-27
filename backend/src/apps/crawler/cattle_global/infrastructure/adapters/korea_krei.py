"""韩国 KREI / MAFRA 数据下载适配器。

数据来源：
- 主: KREI (Korea Rural Economic Institute) https://www.krei.re.kr/
- 降级: UN Comtrade

写入 cattle_korea.db。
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

_KOREA_HANWOO_DDL: str = """
CREATE TABLE IF NOT EXISTS korea_hanwoo (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT '',
    grade TEXT NOT NULL DEFAULT '',
    head_count INTEGER DEFAULT 0,
    price_krw_per_kg REAL,
    carcass_weight_kg REAL,
    source TEXT NOT NULL DEFAULT 'FAOSTAT',
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, category, grade, source)
)
"""

_KOREA_IMPORTS_DDL: str = """
CREATE TABLE IF NOT EXISTS korea_imports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    origin TEXT NOT NULL,
    product TEXT NOT NULL DEFAULT 'Beef',
    value_usd REAL,
    quantity_kg REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, origin, product)
)
"""

_COMTRADE_BASE: str = "https://comtradeapi.un.org/public/v1/preview"

# 2026-08-24 数据治理：UN Comtrade 单年快照（exports/imports 小表）已停用。
# 全量贸易数据在 cattle_comtrade.db（comtrade_trade / comtrade_trade_by_partner），
# 各国家库不再落单年快照，避免重复存储与日期口径歧义。恢复时置 True。
_COMTRADE_SNAPSHOT_ENABLED: bool = False
_KOREA_SUPPLIERS: list[str] = ["AUS", "USA", "NZL", "CAN", "MEX"]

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


async def fetch_korea(source_db_path: str, full_refresh: bool = False) -> dict[str, int]:
    from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import _load_env

    _load_env()
    proxy_url: str | None = _os.environ.get("PROXY_HTTP") or _os.environ.get("HTTP_PROXY") or None

    db_path = Path(source_db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA foreign_keys=ON")

    total_inserted, total_skipped, total_errors = 0, 0, 0

    try:
        conn.execute(_KOREA_HANWOO_DDL)
        conn.execute(_KOREA_IMPORTS_DDL)
        conn.commit()

        # ── 数据治理（2026-08-27 数据真实性红线）──
        # 本土源无可写数据路径：_COMTRADE_SNAPSHOT_ENABLED=False 时仅做可达性
        # GET，不产生任何数据行。必须如实报失败，禁止空转假成功
        # （0 行却返回 success=True 会让采集"成功"掩盖"未采集"）。
        if not _COMTRADE_SNAPSHOT_ENABLED:
            logger.warning(
                "Korea KREI: 本土源无数据抽取路径（_COMTRADE_SNAPSHOT_ENABLED=False），0 行"
            )
            return {
                "inserted": 0,
                "skipped": 0,
                "errors": 0,
                "success": False,
                "error_message": "本土源无数据抽取路径（_COMTRADE_SNAPSHOT_ENABLED=False），0 行",
            }

        # ── FAOSTAT QCL 同步已移除（2026-08-24 数据归属规范）──
        # FAOSTAT 为联合国全球数据源，按"国家-本土数据源-表"规范统一由
        # FAOCollector 写入 cattle_fao.db（korea_hanwoo/korea_inventory 已迁移）。
        # 本适配器仅处理韩国本土数据源（KREI 等）。

        # ── 增量检查：12 小时内已获取则整体跳过 ──
        if not full_refresh:
            try:
                if should_skip_api_call(conn, "korea_krei", min_interval_hours=12):
                    logger.info("Korea KREI: skipped due to recent fetch (< 12h)")
                    return {"inserted": 0, "skipped": 1, "errors": 0}
            except Exception as exc:
                logger.debug("Korea KREI: should_skip_api_call error, fallback to full fetch: %s", exc)

        timeout = aiohttp.ClientTimeout(total=60)
        headers = {"User-Agent": "cattle-global/1.0", "Accept": "application/json"}

        async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
            # KREI 页面可达性
            try:
                async with session.get("https://www.krei.re.kr/eng/index.do", proxy=proxy_url) as resp:
                    if resp.status == 200:
                        logger.info("Korea KREI: page accessible")
                    else:
                        total_errors += 1
            except aiohttp.ClientError as exc:
                logger.debug("Korea KREI: %s", exc)
                total_errors += 1

            # UN Comtrade 进口数据
            # 增量: 查询 korea_imports 的 MAX(date)，已有目标年份数据则跳过
            _imports_skip = False
            try:
                _imports_last_date = get_last_date(conn, "korea_imports", "date")
                if _imports_last_date:
                    _imports_last_year = int(_imports_last_date[:4])
                    if _imports_last_year >= int(__import__("datetime").datetime.now().year):
                        logger.info(
                            "Korea Comtrade: imports data already up to %d, skipping",
                            _imports_last_year,
                        )
                        _imports_skip = True
            except (ValueError, TypeError, sqlite3.Error) as exc:
                logger.debug("Korea Comtrade: incremental check failed, fallback to full fetch: %s", exc)

            if not _imports_skip and _COMTRADE_SNAPSHOT_ENABLED:
                for supplier in _KOREA_SUPPLIERS:
                    for hs_code, hs_desc in [("0201", "Beef Fresh/Chilled"), ("0202", "Beef Frozen")]:
                        try:
                            ins, skp, err = await _fetch_comtrade_import(
                                session,
                                "KOR",
                                supplier,
                                hs_code,
                                hs_desc,
                                conn,
                                "korea_imports",
                                proxy_url,
                            )
                            total_inserted += ins
                            total_skipped += skp
                            total_errors += err
                        except Exception as exc:
                            logger.debug("Korea Comtrade %s→KOR: %s", supplier, exc)
                            total_errors += 1

        # ── 记录获取元数据 ──
        try:
            _meta_last_date = get_last_date(conn, "korea_imports", "date")
            record_fetch_meta(conn, "korea_krei", last_date=_meta_last_date)
        except Exception as exc:
            logger.debug("Korea KREI: record_fetch_meta failed: %s", exc)

    finally:
        conn.close()

    logger.info("Korea fetch complete: inserted=%d, skipped=%d, errors=%d", total_inserted, total_skipped, total_errors)
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


async def _fetch_comtrade_import(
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
        "flowCode": "M",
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
                f"INSERT INTO {table} (date, origin, product, value_usd, quantity_kg) "
                "VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT(date, origin, product) DO UPDATE SET "
                "value_usd=excluded.value_usd, quantity_kg=excluded.quantity_kg",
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
