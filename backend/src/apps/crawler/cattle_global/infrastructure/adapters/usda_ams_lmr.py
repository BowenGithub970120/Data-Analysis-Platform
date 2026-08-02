"""USDA AMS LMR (Livestock Mandatory Reporting) 数据下载适配器。

数据来源：USDA AMS LMPRS API
- Base URL: https://mpr.datamart.ams.usda.gov/services/v1.1/reports/
- 无需认证，公开访问，返回 JSON 格式
- 中国大陆需通过代理访问

拉取的报告（牛产业链核心）：
- LM_CT100: 5 Area Daily Weighted Average Direct Slaughter Cattle - Negotiated
- LM_CT106: National Weekly Boxed Beef Cutout and Boxed Beef Cuts
- LM_CT154: National Weekly Direct Slaughter Cattle - Prior Week
- LM_CT155: National Weekly Direct Slaughter Cattle - Formulated & Forward Contract

写入 cattle_usa.db 的：
- ams_lmr_cattle_prices: 活牛价格（直接交易、远期合同）
- ams_lmr_boxed_beef: 箱装牛肉切块价格
- usda_lmprs_prices: 活牛价格映射表（供 usda_market_price_db.py 查询层使用）
"""

from __future__ import annotations

import logging
import os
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

# ━━━ LMR API 配置 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

LMR_BASE_URL: str = "https://mpr.datamart.ams.usda.gov/services/v1.1/reports"

# 报告配置：slug_id → 表名映射
# USDA 已从旧 LM_CTxxx slug 迁移到数字 slug_id（约 2025-12 之后）
# 旧 slug 返回 "Invalid slug id"
LMR_REPORTS: list[dict[str, str]] = [
    {
        "slug": "2466",   # 原 LM_CT100
        "table": "ams_lmr_cattle_prices",
        "desc": "5 Area Daily Direct Slaughter Cattle - Negotiated (活牛直接交易-议价)",
    },
    {
        "slug": "2481",   # 原 LM_CT154
        "table": "ams_lmr_cattle_prices",
        "desc": "National Weekly Direct Slaughter Cattle - Prior Week (上周直接交易汇总)",
    },
    {
        "slug": "2482",   # 原 LM_CT155
        "table": "ams_lmr_cattle_prices",
        "desc": "National Weekly Direct Slaughter Cattle - Formulated & Forward (公式/远期合同)",
    },
    {
        "slug": "2656",   # 原 LM_CT106
        "table": "ams_lmr_cattle_prices",
        "desc": "National Daily Slaughter Cattle - Committed & Delivered (日度活牛履约数据)",
    },
    {
        "slug": "2461",   # LM_XB459
        "table": "ams_lmr_boxed_beef",
        "desc": "National Weekly Boxed Beef Cutout & Boxed Beef Cuts - Negotiated Sales (箱装牛肉切块价格)",
    },
]

# allSections=true 需要 lastReports 或 q= 参数，否则返回错误
LMR_LAST_REPORTS: int = 365

# ━━━ DDL ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_LMR_CATTLE_PRICES_DDL: str = """
CREATE TABLE IF NOT EXISTS ams_lmr_cattle_prices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_date TEXT NOT NULL,
    report_slug TEXT NOT NULL,
    report_end_date TEXT,
    published_at TEXT,
    category TEXT NOT NULL DEFAULT '',
    quality_grade TEXT NOT NULL DEFAULT '',
    weight_range TEXT NOT NULL DEFAULT '',
    trade_type TEXT NOT NULL DEFAULT '',
    price_type TEXT NOT NULL DEFAULT 'weighted_avg',
    price_dollars_per_cwt REAL,
    head_count INTEGER DEFAULT 0,
    avg_weight_lbs REAL,
    avg_dress_pct REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(report_date, report_slug, category, quality_grade, weight_range, trade_type)
)
"""

_LMR_BOXED_BEEF_DDL: str = """
CREATE TABLE IF NOT EXISTS ams_lmr_boxed_beef (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_date TEXT NOT NULL,
    report_slug TEXT NOT NULL DEFAULT 'LM_CT106',
    report_end_date TEXT,
    published_at TEXT,
    cutout_name TEXT NOT NULL,
    quality_grade TEXT NOT NULL DEFAULT '',
    cut_type TEXT NOT NULL DEFAULT '',
    price_type TEXT NOT NULL DEFAULT 'cutout_value',
    price_dollars_per_cwt REAL,
    load_count INTEGER DEFAULT 0,
    change_prev_week REAL,
    change_prev_year REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(report_date, cutout_name, quality_grade, price_type)
)
"""

# usda_lmprs_prices 表 DDL — 供 usda_market_price_db.py 查询层使用
# AMS LMR 活牛价格数据映射到此表，解决「幽灵表」问题
_LMR_PRICES_DDL: str = """
CREATE TABLE IF NOT EXISTS usda_lmprs_prices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_type TEXT NOT NULL,
    report_begin_date TEXT NOT NULL,
    report_end_date TEXT,
    price_dollars_per_cwt REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(report_type, report_begin_date)
)
"""


# ━━━ 主函数 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def fetch_ams_lmr(source_db_path: str, full_refresh: bool = False) -> dict[str, int]:
    """从 USDA AMS LMR API 拉取牛价数据并写入源 DB。

    Args:
        source_db_path: 源 DB 路径（cattle_usa.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    db_path = Path(source_db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    total_inserted: int = 0
    total_skipped: int = 0
    total_errors: int = 0

    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
    conn.row_factory = sqlite3.Row

    try:
        # 确保表存在
        conn.execute(_LMR_CATTLE_PRICES_DDL)
        conn.execute(_LMR_BOXED_BEEF_DDL)
        conn.execute(_LMR_PRICES_DDL)
        conn.commit()

        # 增量：时间窗口检查（避免短时间内重复调用）
        if not full_refresh:
            try:
                if should_skip_api_call(conn, "usda_ams_lmr", min_interval_hours=6):
                    logger.info("LMR: skipped due to recent fetch within 6h")
                    return {"inserted": 0, "skipped": 0, "errors": 0}
            except Exception as exc:
                logger.debug("LMR: time-window check failed, proceeding: %s", exc)

        # 获取代理配置（中国大陆需代理访问 USDA API）
        from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import _load_env
        _load_env()
        proxy_url: str | None = os.environ.get("PROXY_HTTP") or os.environ.get("HTTP_PROXY") or None

        timeout = aiohttp.ClientTimeout(total=60)
        headers: dict[str, str] = {
            "User-Agent": "cattle-global/1.0",
            "Accept": "application/json",
        }

        async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
            for report_info in LMR_REPORTS:
                slug: str = report_info["slug"]
                table: str = report_info["table"]
                desc: str = report_info["desc"]

                logger.info("LMR: fetching %s (%s) — %s", slug, table, desc)

                try:
                    inserted, skipped, errors = await _fetch_single_lmr_report(
                        session=session,
                        slug=slug,
                        table=table,
                        conn=conn,
                        proxy_url=proxy_url,
                        full_refresh=full_refresh,
                    )
                    total_inserted += inserted
                    total_skipped += skipped
                    total_errors += errors
                    logger.info(
                        "LMR %s: inserted=%d, skipped=%d, errors=%d",
                        slug, inserted, skipped, errors,
                    )
                except Exception as exc:
                    logger.exception("LMR %s: fetch failed: %s", slug, exc)
                    total_errors += 1

        # 记录获取元数据
        try:
            last_date = get_last_date(conn, "ams_lmr_cattle_prices", "report_date")
            record_fetch_meta(conn, "usda_ams_lmr", last_date=last_date)
        except Exception as exc:
            logger.debug("LMR: failed to record fetch meta: %s", exc)

    finally:
        conn.close()

    logger.info(
        "LMR fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted, total_skipped, total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


# ━━━ 单报告拉取 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def _fetch_single_lmr_report(
    session: aiohttp.ClientSession,
    slug: str,
    table: str,
    conn: sqlite3.Connection,
    proxy_url: str | None = None,
    full_refresh: bool = False,
) -> tuple[int, int, int]:
    """拉取单个 LMR 报告数据并写入 DB。

    使用 allSections=true + lastReports=N 参数获取完整结构化数据。
    USDA API 在 2025-12 后迁移到数字 slug_id，响应格式也变为顶层 list。
    """
    url: str = f"{LMR_BASE_URL}/{slug}"
    params: dict[str, str | int] = {
        "allSections": "true",
        "lastReports": LMR_LAST_REPORTS,
    }

    async with session.get(url, params=params, proxy=proxy_url) as resp:
        if resp.status != 200:
            logger.warning("LMR %s: HTTP %d", slug, resp.status)
            return 0, 0, 1

        data: Any = await resp.json()

    inserted: int = 0
    skipped: int = 0
    errors: int = 0

    # LMR API 返回格式已变更（2025-12 后）：
    # 新格式: [{"reportSection": "Summary", "results": [...]}, {"reportSection": "Detail", "results": [...]}, ...]
    # 旧格式: {"results": [...], ...} 或 {"reportSections": [...]}
    results: list[dict[str, Any]] = []

    if isinstance(data, list):
        # 新格式：顶层是 list，每个元素是 section dict
        for section in data:
            if isinstance(section, dict):
                section_results = section.get("results", [])
                if isinstance(section_results, list):
                    results.extend(section_results)
    elif isinstance(data, dict):
        # 旧格式兼容
        direct_results = data.get("results", [])
        if direct_results:
            results = direct_results
        else:
            sections = data.get("reportSections", [])
            for section in sections:
                results.extend(section.get("results", []))

    if not results:
        logger.debug("LMR %s: no results found in response", slug)
        return 0, 0, 0

    # 增量：查询已有最新日期，跳过已存在的记录
    last_date: str | None = None
    if not full_refresh:
        try:
            last_date = get_last_date(conn, table, "report_date")
        except Exception:
            last_date = None

    for item in results:
        # 增量跳过：跳过 report_date <= last_date 的记录
        if last_date:
            item_date = _normalize_date(item.get("report_date", ""))
            if item_date and item_date <= last_date:
                skipped += 1
                continue
        try:
            if table == "ams_lmr_cattle_prices":
                _insert_cattle_price(conn, item, slug)
            elif table == "ams_lmr_boxed_beef":
                _insert_boxed_beef(conn, item, slug)
            inserted += 1
        except sqlite3.IntegrityError:
            skipped += 1
        except Exception as exc:
            logger.debug("LMR %s: insert error: %s", slug, exc)
            errors += 1

    conn.commit()
    return inserted, skipped, errors


# ━━━ 数据插入 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _insert_cattle_price(
    conn: sqlite3.Connection,
    item: dict[str, Any],
    slug: str,
) -> None:
    """插入一条活牛价格记录。

    适配 USDA AMS API 2025-12 后新字段名：
    - 旧字段: category, quality_grade, weight_range, trade_type, price_dollars_per_cwt
    - 新字段: class_description, grade_description, weight_range_low/high/avg,
              selling_basis_description, weighted_avg_price

    同时兼容旧格式字段名（以旧字段为 fallback）。
    report_date 从 MM/DD/YYYY 转为 YYYY-MM-DD。
    """
    report_date: str = _normalize_date(_safe_str(item.get("report_date", "")))
    report_end_date: str = _normalize_date(_safe_str(item.get("report_end_date", "")))
    published_at: str = _safe_str(item.get("published_at", ""))

    # 新 API 字段 → 旧 DB 字段映射（新字段优先，旧字段 fallback）
    category: str = _safe_str(
        item.get("class_description", "")
        or item.get("category", "")
        or item.get("cattle_type", "")
    )
    quality_grade: str = _safe_str(
        item.get("grade_description", "")
        or item.get("quality_grade", "")
        or item.get("grade", "")
    )
    # weight_range: 新 API 拆分为 low/high/avg，拼接为 "low-high (avg avg)"
    weight_low = _safe_float(item.get("weight_range_low"))
    weight_high = _safe_float(item.get("weight_range_high"))
    weight_avg = _safe_float(item.get("weight_range_avg"))
    if weight_low is not None and weight_high is not None:
        if weight_avg is not None:
            weight_range = f"{int(weight_low)}-{int(weight_high)} (avg {int(weight_avg)})"
        else:
            weight_range = f"{int(weight_low)}-{int(weight_high)}"
    else:
        weight_range = _safe_str(item.get("weight_range", "") or item.get("weight", ""))
    trade_type: str = _safe_str(
        item.get("selling_basis_description", "")
        or item.get("trade_type", "")
        or item.get("purchase_type", "")
    )
    price_type: str = _safe_str(item.get("price_type", "weighted_avg"))
    # 新 API: weighted_avg_price，旧 API: price_dollars_per_cwt / price
    price: float | None = _safe_float(
        item.get("weighted_avg_price")
        or item.get("price_dollars_per_cwt")
        or item.get("price")
    )
    head_count: int = _safe_int(item.get("head_count", 0))
    avg_weight: float | None = _safe_float(item.get("avg_weight_lbs") or item.get("avg_weight"))
    avg_dress: float | None = _safe_float(item.get("avg_dress_pct") or item.get("dress_pct"))

    if not report_date:
        raise ValueError("Missing report_date")

    conn.execute(
        """
        INSERT OR IGNORE INTO ams_lmr_cattle_prices (
            report_date, report_slug, report_end_date, published_at,
            category, quality_grade, weight_range, trade_type, price_type,
            price_dollars_per_cwt, head_count, avg_weight_lbs, avg_dress_pct
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            report_date, slug, report_end_date, published_at,
            category, quality_grade, weight_range, trade_type, price_type,
            price, head_count, avg_weight, avg_dress,
        ),
    )

    # 同步映射到 usda_lmprs_prices 表（供 usda_market_price_db.py 查询层使用）
    if price is not None:
        parts = [p for p in (category, quality_grade, weight_range, trade_type) if p]
        report_type = " ".join(parts) if parts else slug
        _insert_lmprs_price(conn, report_type, report_date, report_end_date, price)


def _insert_lmprs_price(
    conn: sqlite3.Connection,
    report_type: str,
    report_begin_date: str,
    report_end_date: str,
    price_dollars_per_cwt: float,
) -> None:
    """将活牛价格映射写入 usda_lmprs_prices 表。

    此表是 usda_market_price_db.py 查询层所期望的表，
    之前因无人写入而成为「幽灵表」。
    """
    conn.execute(
        """
        INSERT INTO usda_lmprs_prices (report_type, report_begin_date, report_end_date, price_dollars_per_cwt)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(report_type, report_begin_date) DO UPDATE SET
            report_end_date = excluded.report_end_date,
            price_dollars_per_cwt = excluded.price_dollars_per_cwt
        """,
        (report_type, report_begin_date, report_end_date, price_dollars_per_cwt),
    )


def _insert_boxed_beef(
    conn: sqlite3.Connection,
    item: dict[str, Any],
    slug: str,
) -> None:
    """插入一条箱装牛肉切块价格记录。

    适配 USDA AMS API 2025-12 后新字段名：
    - 新 API slug 2461 (LM_XB459): National Weekly Boxed Beef Cutout & Boxed Beef Cuts
    - 新字段: cutout_name (或 cutout_description), quality_grade (或 grade_description),
              cut_type (或 primal), price_dollars_per_cwt (或 weighted_avg_price)

    同时兼容旧格式字段名（以旧字段为 fallback）。
    report_date 从 MM/DD/YYYY 转为 YYYY-MM-DD。
    """
    report_date: str = _normalize_date(_safe_str(item.get("report_date", "")))
    report_end_date: str = _normalize_date(_safe_str(item.get("report_end_date", "")))
    published_at: str = _safe_str(item.get("published_at", ""))
    cutout_name: str = _safe_str(
        item.get("cutout_name", "")
        or item.get("cutout_description", "")
        or item.get("cutout", "")
    )
    quality_grade: str = _safe_str(
        item.get("quality_grade", "")
        or item.get("grade_description", "")
        or item.get("grade", "")
    )
    cut_type: str = _safe_str(
        item.get("cut_type", "")
        or item.get("primal", "")
        or item.get("cut_type_description", "")
    )
    price_type: str = _safe_str(item.get("price_type", "cutout_value"))
    # 新 API: weighted_avg_price，旧 API: price_dollars_per_cwt / price
    price: float | None = _safe_float(
        item.get("price_dollars_per_cwt")
        or item.get("weighted_avg_price")
        or item.get("price")
    )
    load_count: int = _safe_int(item.get("load_count", 0))
    change_prev_week: float | None = _safe_float(item.get("change_prev_week"))
    change_prev_year: float | None = _safe_float(item.get("change_prev_year"))

    if not report_date or not cutout_name:
        raise ValueError(f"Missing required fields: report_date={report_date}, cutout_name={cutout_name}")

    conn.execute(
        """
        INSERT OR IGNORE INTO ams_lmr_boxed_beef (
            report_date, report_slug, report_end_date, published_at,
            cutout_name, quality_grade, cut_type, price_type,
            price_dollars_per_cwt, load_count,
            change_prev_week, change_prev_year
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            report_date, slug, report_end_date, published_at,
            cutout_name, quality_grade, cut_type, price_type,
            price, load_count, change_prev_week, change_prev_year,
        ),
    )


# ━━━ 辅助函数 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _normalize_date(val: str) -> str:
    """将 MM/DD/YYYY 格式转换为 YYYY-MM-DD，兼容已有 YYYY-MM-DD 格式。

    新 API 返回 MM/DD/YYYY（如 "01/15/2026"），
    DB 期望 YYYY-MM-DD（如 "2026-01-15"）。
    """
    if not val:
        return ""
    # 已是 YYYY-MM-DD 格式
    if len(val) == 10 and val[4] == "-":
        return val
    # 尝试解析 MM/DD/YYYY
    parts = val.split("/")
    if len(parts) == 3:
        try:
            month, day, year = parts
            return f"{int(year):04d}-{int(month):02d}-{int(day):02d}"
        except (ValueError, TypeError):
            pass
    # 无法识别格式，原样返回
    logger.debug("_normalize_date: unrecognized date format: %r", val)
    return val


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


def _safe_int(val: Any) -> int:
    if val is None:
        return 0
    try:
        return int(val)
    except (TypeError, ValueError):
        return 0
