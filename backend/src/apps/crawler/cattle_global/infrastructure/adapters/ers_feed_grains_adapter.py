"""USDA ERS Feed Grains Yearbook 数据下载适配器。

数据来源：USDA ERS Feed Grains Yearbook (CSV)。
拉取玉米、高粱、大麦、燕麦的 Feed Use, Production, Stocks 等数据。

写入 cattle_usa.db 的表 ers_feed_grains。

环境变量：
- 无需额外 API Key（公开 CSV 下载）

迁移模式：遵循现有 adapter 的函数式模式（参考 nass_cold_storage_adapter.py）。

2026-07-14 修复：
- 旧 URL (ers.usda.gov/webdocs/DataFiles/48748/...) 已 404
- 改为硬编码 CSV 直链下载
- 列名映射更新: SC_Commodity_Desc → commodity, SC_Attribute_Desc → metric,
  Amount → value, Year_ID → year
- 仅取 SC_GeographyIndented_Desc == 'United States' 的行

2026-09-14 修复（本轮 FAIL: SSLEOFError UNEXPECTED_EOF_WHILE_READING）:
- requests(urllib3) 在 www.ers.usda.gov 上 TLS 握手被中途重置，aiohttp 可正常取到 200
- _download_csv_sync 改为走 http_client.fetch_bytes_sync（aiohttp + 直连失败回退代理
  + SSL EOF 专项重试），不再直接用 requests
"""

from __future__ import annotations

import asyncio
import csv
import logging
import sqlite3
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path
from typing import Any

import aiohttp

from backend.src.shared.core.ssrf import guarded_session
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import (
    fetch_bytes_sync,
)
from backend.src.apps.crawler.cattle_global.infrastructure.shared.backup_guard import backup_db
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    check_remote_file_changed,
    get_last_date,
    get_proxy,
    record_fetch_meta,
    should_skip_api_call,
)

logger = logging.getLogger(__name__)

# ━━━ 数据源配置 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# USDA ERS Feed Grains Yearbook CSV 直接下载链接（硬编码，ERS 更新版本号时需手动修改）
ERS_FEED_GRAINS_CSV_URL: str = "https://www.ers.usda.gov/media/5766/feed-grains-yearbook-tables-all-years.csv?v=64701"

# 关注的商品
FEED_GRAIN_COMMODITIES: list[str] = ["Corn", "Sorghum", "Barley", "Oats"]

HTTP_TIMEOUT: int = 120  # requests 库下载 18MB CSV 约 7 秒，120s 足够

# ━━━ DDL ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_ERS_FEED_GRAINS_DDL: str = """
CREATE TABLE IF NOT EXISTS ers_feed_grains (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    commodity TEXT NOT NULL,
    metric TEXT NOT NULL,
    unit TEXT NOT NULL DEFAULT '',
    year INTEGER NOT NULL,
    value REAL,
    source_url TEXT NOT NULL DEFAULT '',
    fetched_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(commodity, metric, year)
)
"""


# ━━━ 主函数 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def fetch_ers_feed_grains(source_db_path: str, full_refresh: bool = False) -> dict[str, int]:
    """从 USDA ERS Feed Grains Yearbook CSV 拉取饲料谷物数据并写入源 DB。

    流程：
    1. GET ERS 页面 HTML
    2. 用 BeautifulSoup 提取 CSV 下载链接
    3. 下载 CSV
    4. 解析并写入源 DB

    Args:
        source_db_path: 源 DB 路径（cattle_usa.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    db_path = Path(source_db_path)
    total_inserted: int = 0
    total_skipped: int = 0
    total_errors: int = 0

    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
    conn.row_factory = sqlite3.Row

    # full_refresh: 强制重新下载写入。数据表不清空——写入路径按
    # UNIQUE(commodity, metric, year) 做 INSERT OR IGNORE（幂等 upsert），
    # 避免清表后灌数失败丢数据。
    if full_refresh:
        backup_db(str(db_path), "ers_feed_grains_full_refresh")
        logger.info("ERS Feed Grains: full_refresh enabled, upsert overwrite")

    try:
        conn.execute(_ERS_FEED_GRAINS_DDL)
        conn.commit()

        # 增量：时间窗口检查（避免短时间内重复调用）
        if not full_refresh:
            try:
                if should_skip_api_call(conn, "ers_feed_grains", min_interval_hours=12):
                    logger.info("ERS Feed Grains: skipped due to recent fetch within 12h")
                    return {"inserted": 0, "skipped": 0, "errors": 0}
            except Exception as exc:
                logger.debug("ERS Feed Grains: time-window check failed, proceeding: %s", exc)

        csv_url = ERS_FEED_GRAINS_CSV_URL
        etag: str | None = None
        last_mod: str | None = None

        # 增量：远程文件变更检查（非 full_refresh 时可跳过下载）
        if not full_refresh:
            try:
                head_timeout = aiohttp.ClientTimeout(total=30)
                async with guarded_session(timeout=head_timeout) as head_session:
                    changed, etag, last_mod = await check_remote_file_changed(
                        head_session, csv_url, conn, "ers_feed_grains", get_proxy()
                    )
                if not changed:
                    logger.info("ERS Feed Grains: file unchanged, skipping download and parse")
                    try:
                        record_fetch_meta(conn, "ers_feed_grains")
                    except Exception as _e:
                        logger.warning(
                            "Swallowed exception (non-fatal, observability added): %s",
                            _e,
                            exc_info=True,
                        )
                    return {"inserted": 0, "skipped": 0, "errors": 0}
            except Exception as exc:
                logger.debug("ERS Feed Grains: file change check failed, will download: %s", exc)

        # 使用 requests 而非 aiohttp：aiohttp 在此 ERS 服务器上持续超时
        # curl 和 requests 均可在 6-7 秒内完成下载
        try:
            csv_text = await asyncio.to_thread(_download_csv_sync, csv_url, HTTP_TIMEOUT)
            logger.info("ERS Feed Grains: downloaded CSV (%d chars)", len(csv_text))
        except Exception as exc:
            logger.warning("ERS Feed Grains: HTTP error downloading CSV: %s", exc)
            total_errors += 1
            return {"inserted": 0, "skipped": 0, "errors": total_errors}

        # 步骤 2：解析并插入（增量：跳过已有年份）
        inserted, skipped, errors = _parse_and_insert_feed_grains(
            conn=conn,
            csv_text=csv_text,
            source_url=csv_url,
        )
        total_inserted += inserted
        total_skipped += skipped
        total_errors += errors

        # 记录获取元数据
        try:
            last_year = get_last_date(conn, "ers_feed_grains", "year")
            record_fetch_meta(conn, "ers_feed_grains", last_date=last_year, etag=etag, last_modified=last_mod)
        except Exception as exc:
            logger.debug("ERS Feed Grains: failed to record fetch meta: %s", exc)

    finally:
        conn.close()

    logger.info(
        "ERS Feed Grains fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted,
        total_skipped,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


# ━━━ CSV 解析与插入 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _parse_and_insert_feed_grains(
    conn: sqlite3.Connection,
    csv_text: str,
    source_url: str,
) -> tuple[int, int, int]:
    """解析 USDA ERS Feed Grains Yearbook CSV 并插入 ers_feed_grains 表。

    新版 CSV 列名（ERS 2025+ 重构后）：
    - SC_Commodity_Desc → commodity
    - SC_Attribute_Desc → metric
    - Amount → value
    - Year_ID → year
    - SC_GeographyIndented_Desc → 过滤 United States

    只取 SC_GeographyIndented_Desc == 'United States' 的行。
    只取关注的商品 (Corn, Sorghum, Barley, Oats)。
    unit 默认 "Million bushels"。

    Returns:
        (inserted, skipped, errors)
    """
    inserted: int = 0
    skipped: int = 0
    errors: int = 0

    reader = csv.DictReader(StringIO(csv_text))
    if reader.fieldnames is None:
        logger.warning("ERS Feed Grains: CSV has no header, skipping")
        return inserted, skipped, errors

    # 检测 CSV 格式：新版 ERS 格式 vs 旧版格式
    header_lower: list[str] = [h.lower().strip().strip('"') for h in reader.fieldnames]

    # 新版格式: table_group, table_name, commodity_group, commodity, attribute, geography, year, ...
    # 旧版格式: SC_Commodity_Desc, SC_Attribute_Desc, Year_ID, Amount, ...
    is_new_format: bool = "commodity" in header_lower and "attribute" in header_lower and "geography" in header_lower
    is_long_format: bool = is_new_format or any(
        col in header_lower for col in ["year_id", "sc_commodity_desc", "sc_attribute_desc"]
    )

    fetched_at: str = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    if is_long_format:
        inserted, skipped, errors = _parse_long_format(
            conn=conn,
            reader=reader,
            header_lower=header_lower,
            source_url=source_url,
            fetched_at=fetched_at,
        )
    else:
        # 回退到旧的宽格式解析（年份作为列头）
        inserted, skipped, errors = _parse_wide_format(
            conn=conn,
            csv_text=csv_text,
            source_url=source_url,
            fetched_at=fetched_at,
        )

    conn.commit()
    return inserted, skipped, errors


def _parse_long_format(
    conn: sqlite3.Connection,
    reader: csv.DictReader,
    header_lower: list[str],
    source_url: str,
    fetched_at: str,
) -> tuple[int, int, int]:
    """解析长格式 CSV（新版 ERS 格式）。

    新版列名（2025+ ERS 重构后）:
    commodity, attribute, geography, year, unit, amount

    旧版列名（SC_ 前缀）:
    SC_Commodity_Desc, SC_Attribute_Desc, SC_GeographyIndented_Desc, Year_ID, Amount
    """
    inserted: int = 0
    skipped: int = 0
    errors: int = 0

    def get_col(row: dict[str, str], candidates: list[str]) -> str:
        """从 row 中获取第一个匹配的候选列的值。"""
        for candidate in candidates:
            # 精确匹配
            if candidate in row:
                val = row[candidate]
                if val:
                    return val.strip().strip('"')
            # 大小写不敏感匹配
            for key in row:
                if key.lower().strip() == candidate.lower().strip():
                    val = row[key]
                    if val:
                        return val.strip().strip('"')
        return ""

    # 增量：查询已有最新年份，跳过已存在的年份行
    skip_year: int | None = None
    try:
        _last = get_last_date(conn, "ers_feed_grains", "year")
        if _last:
            skip_year = int(_last)
    except Exception:
        skip_year = None

    for row in reader:
        commodity: str = get_col(row, ["commodity", "SC_Commodity_Desc", "Commodity_Desc", "Commodity"])
        metric: str = get_col(row, ["attribute", "SC_Attribute_Desc", "Attribute_Desc", "Attribute"])
        geography: str = get_col(row, ["geography", "SC_GeographyIndented_Desc", "Geography_Desc", "Geography"])
        year_str: str = get_col(row, ["year", "Year_ID", "Year", "Marketing_Year"])
        amount_str: str = get_col(row, ["amount", "Amount", "Value"])
        unit: str = get_col(row, ["unit", "SC_Unit_Desc", "Unit_Desc", "Unit"])

        # 过滤：仅 United States
        if geography.lower() != "united states":
            continue

        # 过滤：仅关注的商品
        if commodity not in FEED_GRAIN_COMMODITIES:
            continue

        # 解析年份
        try:
            year: int = int(year_str)
        except (ValueError, TypeError):
            continue

        # 增量跳过：跳过已存在的年份行
        if skip_year is not None and year <= skip_year:
            continue

        # 解析数值
        value: float | None = _safe_float(amount_str)
        if value is None:
            continue

        # 单位兜底
        if not unit:
            unit = "Million bushels"

        try:
            conn.execute(
                """
                INSERT OR IGNORE INTO ers_feed_grains (
                    commodity, metric, unit, year, value, source_url, fetched_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (commodity, metric, unit, year, value, source_url, fetched_at),
            )
            changes = conn.execute("SELECT changes()").fetchone()[0]
            if changes > 0:
                inserted += 1
            else:
                skipped += 1
        except sqlite3.IntegrityError:
            skipped += 1
        except Exception as exc:
            logger.warning("ERS Feed Grains: insert error: %s", exc)
            errors += 1

    return inserted, skipped, errors


def _parse_wide_format(
    conn: sqlite3.Connection,
    csv_text: str,
    source_url: str,
    fetched_at: str,
) -> tuple[int, int, int]:
    """解析宽格式 CSV（旧版 ERS 格式，年份作为列头）。

    回退逻辑，当新版长格式检测失败时使用。
    """
    inserted: int = 0
    skipped: int = 0
    errors: int = 0

    # 增量：查询已有最新年份，跳过已存在的年份行
    skip_year: int | None = None
    try:
        _last = get_last_date(conn, "ers_feed_grains", "year")
        if _last:
            skip_year = int(_last)
    except Exception:
        skip_year = None

    reader = csv.reader(StringIO(csv_text))
    rows: list[list[str]] = list(reader)

    if len(rows) < 2:
        logger.warning("ERS Feed Grains: CSV has fewer than 2 rows, skipping")
        return inserted, skipped, errors

    header: list[str] = [h.strip() for h in rows[0]]
    year_col_indices: list[int] = []
    for idx, col_name in enumerate(header):
        col_lower = col_name.lower()
        if col_lower.startswith("20") or col_lower.startswith("19"):
            try:
                int(col_name[:4])
                year_col_indices.append(idx)
            except ValueError:
                pass
        elif "year" in col_lower or "marketing year" in col_lower:
            year_col_indices.append(idx)

    commodity_col_idx: int = -1
    metric_col_idx: int = -1
    unit_col_idx: int = -1

    for idx, col_name in enumerate(header):
        col_lower = col_name.lower()
        if "commodity" in col_lower or "item" in col_lower or "crop" in col_lower:
            commodity_col_idx = idx
        elif "metric" in col_lower or "attribute" in col_lower or "description" in col_lower:
            if metric_col_idx == -1:
                metric_col_idx = idx
        elif "unit" in col_lower:
            unit_col_idx = idx

    if not year_col_indices:
        for idx in range(1, len(header)):
            try:
                int(header[idx][:4])
                year_col_indices.append(idx)
            except (ValueError, IndexError):
                pass

    for row in rows[1:]:
        if not row or all(cell.strip() == "" for cell in row):
            continue

        padded_row: list[str] = list(row)
        while len(padded_row) < len(header):
            padded_row.append("")

        commodity: str = (
            padded_row[commodity_col_idx].strip()
            if commodity_col_idx >= 0 and commodity_col_idx < len(padded_row)
            else ""
        )
        metric: str = (
            padded_row[metric_col_idx].strip() if metric_col_idx >= 0 and metric_col_idx < len(padded_row) else ""
        )

        if not commodity and not metric and len(padded_row) > 0:
            first_col = padded_row[0].strip()
            for comm in FEED_GRAIN_COMMODITIES:
                if comm.lower() in first_col.lower():
                    commodity = comm
                    remaining = first_col.lower().replace(comm.lower(), "").strip(" ,-;:")
                    if remaining:
                        metric = remaining
                    break
            if not commodity:
                metric = first_col
                commodity = "Feed Grains"

        unit: str = padded_row[unit_col_idx].strip() if unit_col_idx >= 0 and unit_col_idx < len(padded_row) else ""
        if not unit:
            unit = "Million bushels"

        for year_idx in year_col_indices:
            if year_idx >= len(padded_row):
                continue

            try:
                year: int = int(header[year_idx][:4])
            except (ValueError, IndexError):
                continue

            # 增量跳过：跳过已存在的年份行
            if skip_year is not None and year <= skip_year:
                continue

            value_str: str = padded_row[year_idx].strip()
            if not value_str or value_str in ("NA", "N/A", "-", ""):
                continue

            value: float | None = _safe_float(value_str)
            if value is None:
                continue

            try:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO ers_feed_grains (
                        commodity, metric, unit, year, value, source_url, fetched_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (commodity, metric, unit, year, value, source_url, fetched_at),
                )
                if conn.total_changes > 0:
                    inserted += 1
                else:
                    skipped += 1
            except sqlite3.IntegrityError:
                skipped += 1
            except Exception as exc:
                logger.warning("ERS Feed Grains: insert error: %s", exc)
                errors += 1

    return inserted, skipped, errors


# ━━━ 辅助函数 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _safe_float(val: Any) -> float | None:
    """安全转换为浮点数。"""
    if val is None:
        return None
    try:
        cleaned = str(val).replace(",", "").replace("$", "").replace("%", "").strip()
        return float(cleaned)
    except (TypeError, ValueError):
        return None


def _download_csv_sync(url: str, timeout: int) -> str:
    """同步下载 CSV（用于 asyncio.to_thread）。

    使用 requests 而非 aiohttp，因为 aiohttp 在 ERS 服务器上持续超时，
    而 curl 和 requests 均可在 6-7 秒内完成 18MB CSV 下载。

    Args:
        url: CSV 下载 URL
        timeout: 请求超时（秒）

    Returns:
        CSV 文本内容

    Raises:
        RuntimeError: 下载失败（所有连接策略与重试均失败）。
    """
    # 2026-09-14: requests(urllib3) 对 www.ers.usda.gov 会触发
    # SSLError(SSLEOFError(8, 'UNEXPECTED_EOF_WHILE_READING'))；实测 aiohttp 可稳定
    # 取到 200（18.5MB / ~16s）。改用共享的健壮通道，保留直连优先→代理回退。
    return fetch_bytes_sync(
        url,
        timeout=float(timeout),
        retries=3,
        headers={"User-Agent": "Mozilla/5.0 (compatible; cattle-global/1.0)"},
        as_text=True,
    )
