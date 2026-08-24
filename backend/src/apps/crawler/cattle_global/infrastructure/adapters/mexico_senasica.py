"""墨西哥 SENASICA / SIAP 数据下载适配器。

数据来源：
- 主: SIAP (Servicio de Información Agroalimentaria y Pesquera) 公开数据
  - 屠宰量: https://www.gob.mx/siap/
  - 贸易数据: SAT/SIAP 公开统计
- 降级: UN Comtrade (牛肉贸易 HS 0201/0202)

写入 cattle_mexico.db 的表：
- mexico_slaughter: 屠宰量 (月/年×州×品类)
- mexico_exports: 牛肉出口 (月×目的国)

注意: 墨西哥政府数据主要通过 PDF/Excel 发布，无公开 REST API。
此适配器通过 UN Comtrade 获取贸易数据，屠宰数据依赖手动下载的公开统计。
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

# ━━━ DDL ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_MEXICO_SLAUGHTER_DDL: str = """
CREATE TABLE IF NOT EXISTS mexico_slaughter (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT '',
    species TEXT NOT NULL DEFAULT 'Cattle',
    category TEXT NOT NULL DEFAULT '',
    head_count INTEGER DEFAULT 0,
    carcass_weight_kg REAL,
    unit TEXT NOT NULL DEFAULT 'HEAD',
    source TEXT NOT NULL DEFAULT 'FAOSTAT',
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, state, species, category, source)
)
"""

_MEXICO_EXPORTS_DDL: str = """
CREATE TABLE IF NOT EXISTS mexico_exports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    destination TEXT NOT NULL,
    product TEXT NOT NULL DEFAULT 'Beef',
    value_usd REAL,
    quantity_kg REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, destination, product)
)
"""

# UN Comtrade 公开 API
_COMTRADE_BASE: str = "https://comtradeapi.un.org/public/v1/preview"

# 2026-08-24 数据治理：UN Comtrade 单年快照（exports/imports 小表）已停用。
# 全量贸易数据在 cattle_comtrade.db（comtrade_trade / comtrade_trade_by_partner），
# 各国家库不再落单年快照，避免重复存储与日期口径歧义。恢复时置 True。
_COMTRADE_SNAPSHOT_ENABLED: bool = False

# ISO2 → UN M49 数字代码映射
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

# 墨西哥主要牛肉出口目的地
_MEXICO_EXPORT_PARTNERS: list[str] = ["USA", "JPN", "KOR", "CHN", "CAN"]


async def fetch_mexico(source_db_path: str, full_refresh: bool = False) -> dict[str, int]:
    """从墨西哥公开数据源拉取牛产业数据。

    策略:
    1. 屠宰数据: 尝试 SIAP 公开端点 → 不可用时返回空
    2. 出口数据: UN Comtrade API → 不可用时记录错误

    Args:
        source_db_path: 源 DB 路径（cattle_mexico.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import _load_env

    _load_env()
    proxy_url: str | None = _os.environ.get("PROXY_HTTP") or _os.environ.get("HTTP_PROXY") or None

    db_path = Path(source_db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")

    total_inserted: int = 0
    total_skipped: int = 0
    total_errors: int = 0

    try:
        conn.execute(_MEXICO_SLAUGHTER_DDL)
        conn.execute(_MEXICO_EXPORTS_DDL)
        conn.commit()

        # ── FAOSTAT 真实数据覆盖（替代 seed 合成数据）──
        # 仅在 full_refresh 或 slaughter 表仍是月度 seed 假数据时执行；
        # 真实年度数据写入后（日期均为 YYYY-01-01）增量 fetch 自动跳过，避免重复下载/重写。
        try:
            from backend.src.apps.crawler.cattle_global.infrastructure.adapters.faostat_adapter import (
                default_cache_dir,
                ensure_qcl_zip,
                needs_faostat_sync,
                sync_faostat_cattle,
            )

            if full_refresh or needs_faostat_sync(conn, "mexico"):
                _zip = await ensure_qcl_zip(default_cache_dir(), proxy_url)
                sync_faostat_cattle(
                    conn, str(db_path), "mexico", _zip, slaughter_ddl=_MEXICO_SLAUGHTER_DDL
                )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Mexico FAOSTAT sync failed: %s", exc)
            total_errors += 1

        # ── 增量检查：24 小时内已获取则整体跳过 ──
        if not full_refresh:
            try:
                if should_skip_api_call(conn, "mexico_senasica", min_interval_hours=24):
                    logger.info("Mexico SENASICA: skipped due to recent fetch (< 24h)")
                    return {"inserted": 0, "skipped": 1, "errors": 0}
            except Exception as exc:
                logger.debug("Mexico SENASICA: should_skip_api_call error, fallback to full fetch: %s", exc)

        timeout = aiohttp.ClientTimeout(total=60)
        headers: dict[str, str] = {
            "User-Agent": "cattle-global/1.0",
            "Accept": "application/json",
        }

        async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
            # ━━ 屠宰数据 ━━
            # SIAP 公开统计页面（HTML/PDF，非API）
            siap_url: str = "https://www.gob.mx/siap/"
            try:
                async with session.get(siap_url, proxy=proxy_url) as resp:
                    if resp.status == 200:
                        logger.info("Mexico SIAP: page accessible (HTML/PDF, manual download needed)")
                    else:
                        logger.debug("Mexico SIAP: HTTP %d", resp.status)
                        total_errors += 1
            except aiohttp.ClientError as exc:
                logger.debug("Mexico SIAP: HTTP error: %s", exc)
                total_errors += 1

            # ━━ 出口数据 (UN Comtrade 降级) ━━
            # 增量: 查询 mexico_exports 的 MAX(date)，已有目标年份数据则跳过
            _exports_skip = False
            try:
                _exports_last_date = get_last_date(conn, "mexico_exports", "date")
                if _exports_last_date:
                    _exports_last_year = int(_exports_last_date[:4])
                    if _exports_last_year >= int(__import__("datetime").datetime.now().year):
                        logger.info(
                            "Mexico Comtrade: exports data already up to %d, skipping",
                            _exports_last_year,
                        )
                        _exports_skip = True
            except (ValueError, TypeError, sqlite3.Error) as exc:
                logger.debug("Mexico Comtrade: incremental check failed, fallback to full fetch: %s", exc)

            if not _exports_skip and _COMTRADE_SNAPSHOT_ENABLED:
                for partner in _MEXICO_EXPORT_PARTNERS:
                    for hs_code, hs_desc in [("0201", "Beef Fresh/Chilled"), ("0202", "Beef Frozen")]:
                        try:
                            inserted, skipped, errors = await _fetch_comtrade(
                                session=session,
                                reporter="MEX",
                                partner=partner,
                                hs_code=hs_code,
                                hs_desc=hs_desc,
                                conn=conn,
                                table="mexico_exports",
                                proxy_url=proxy_url,
                            )
                            total_inserted += inserted
                            total_skipped += skipped
                            total_errors += errors
                        except Exception as exc:
                            logger.debug("Mexico Comtrade MEX→%s HS%s: %s", partner, hs_code, exc)
                            total_errors += 1

        # ── 记录获取元数据 ──
        try:
            _meta_last_date = get_last_date(conn, "mexico_exports", "date")
            record_fetch_meta(conn, "mexico_senasica", last_date=_meta_last_date)
        except Exception as exc:
            logger.debug("Mexico SENASICA: record_fetch_meta failed: %s", exc)

    finally:
        conn.close()

    logger.info(
        "Mexico fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted,
        total_skipped,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


# ━━━ UN Comtrade 辅助 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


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
    """通过 UN Comtrade preview API 拉取贸易数据。

    API: public/v1/preview/C/A/HS?reporterCode={M49}&partnerCode={M49}&cmdCode={HS}&flowCode=X&period={YYYY}
    """
    reporter_m49 = _ISO2_TO_M49.get(reporter)
    partner_m49 = _ISO2_TO_M49.get(partner)
    if not reporter_m49 or not partner_m49:
        logger.debug("Comtrade: unknown ISO %s or %s", reporter, partner)
        return 0, 0, 1

    url = f"{_COMTRADE_BASE}/C/A/HS"
    params: dict[str, Any] = {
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
        data: dict[str, Any] = json.loads(raw_text)

    inserted: int = 0
    skipped: int = 0
    errors: int = 0

    records = data.get("data", [])
    if not isinstance(records, list):
        return 0, 0, 0

    for record in records:
        year = record.get("period", "")
        if not year:
            continue
        date_str = f"{year}-01-01"
        value_usd = _safe_float(record.get("primaryValue"))
        qty_kg = _safe_float(record.get("netWgt"))

        try:
            conn.execute(
                f"""
                INSERT INTO {table} (date, destination, product, value_usd, quantity_kg)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(date, destination, product) DO UPDATE SET
                    value_usd=excluded.value_usd,
                    quantity_kg=excluded.quantity_kg
                """,
                (date_str, partner, hs_desc, value_usd, qty_kg),
            )
            inserted += 1
        except sqlite3.IntegrityError:
            skipped += 1
        except Exception as exc:
            logger.debug("Comtrade insert error: %s", exc)
            errors += 1

    conn.commit()
    return inserted, skipped, errors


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
