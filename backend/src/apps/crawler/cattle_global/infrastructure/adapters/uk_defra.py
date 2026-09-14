"""UK 数据采集适配器（AHDB + Defra）。

数据来源：
  - AHDB Deadweight Cattle Prices: Azure Blob 固定 URL Excel 文件（周度/月度）
  - AHDB Supermarket Retail Prices: Azure Blob 固定 URL Excel 文件（周度）
  - Defra Slaughter Statistics: GOV.UK 统计页面动态 CSV URL（月度）

写入表：
  - uk_deadweight_prices
  - uk_slaughterings
  - uk_retail_prices
"""

from __future__ import annotations

import asyncio
import hashlib
import io
import logging
import re
from datetime import datetime, timezone
from typing import Any

import httpx
import openpyxl

from backend.src.apps.crawler.cattle_global.infrastructure.shared.backup_guard import backup_db
from backend.src.apps.crawler.infrastructure.db.connection_factory import connect

# check_remote_file_changed 在新版 httpx 中 proxy 参数不兼容，UK adapter 自行实现轻量检测

logger = logging.getLogger(__name__)

# ── AHDB 固定 URL ───────────────────────────────────────────────────────
AHDB_DEADWEIGHT_WEEKLY = (
    "https://projectblue.blob.core.windows.net/media/Default/Market%20Intelligence/"
    "beef/D&A/Prices/Deadweight/Weekly%20deadweight%20cattle%20prices.xlsx"
)
AHDB_DEADWEIGHT_MONTHLY = (
    "https://projectblue.blob.core.windows.net/media/Default/Market%20Intelligence/"
    "beef/D&A/Prices/Deadweight/Monthly%20deadweight%20cattle%20prices.xlsx"
)
AHDB_RETAIL_WEEKLY = (
    "https://projectblue.blob.core.windows.net/media/Default/Market%20Intelligence/"
    "beef%20and%20lamb/Supermarket%20red%20meat%20prices.xlsx"
)

# Defra slaughter statistics page (需要从中解析最新 CSV URL)
DEFRA_SLAUGHTER_PAGE = "https://www.gov.uk/government/statistics/cattle-sheep-and-pig-slaughter"

# httpx 连接池参数（2026-09-14: gov.uk / Azure Blob 在本机网络下偶发被重置连接，
# 原实现直连失败即整体抛异常 → 整源判 FAIL。改为「直连优先，失败回退代理」。）
_HTTPX_TIMEOUT = 60.0
_UK_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)


# 传输层重试次数（见 _httpx_get_with_retry 说明）
UK_HTTP_RETRIES = 4


def _httpx_client_kwargs() -> dict[str, Any]:
    """构造 httpx.AsyncClient 公共参数（直连 / 代理由调用方注入 proxy）。"""
    return {
        "timeout": httpx.Timeout(_HTTPX_TIMEOUT, connect=30.0),
        "follow_redirects": True,
        "headers": {"User-Agent": _UK_UA, "Accept": "*/*"},
    }


async def _probe_reachable(url: str, proxy: str | None) -> bool:
    """用一次轻量 GET 探测某连接策略是否可达（不下载完整内容）。

    仅用于选择「直连 or 代理」，失败不抛异常。
    """
    try:
        async with httpx.AsyncClient(proxy=proxy, **_httpx_client_kwargs()) as probe:
            resp = await probe.get(url, timeout=httpx.Timeout(20.0, connect=15.0))
            return resp.status_code < 500
    except Exception:
        return False


async def _resolve_httpx_proxy() -> str | None:
    """决定 UK 适配器使用的连接策略：直连可达则 None，否则回退 PROXY_HTTP。"""
    from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import (
        discover_proxy,
    )

    proxy = discover_proxy()
    if not proxy:
        return None
    if await _probe_reachable(DEFRA_SLAUGHTER_PAGE, None):
        return None
    if await _probe_reachable(DEFRA_SLAUGHTER_PAGE, proxy):
        logger.warning("UK: 直连 gov.uk 不可达，本轮回退代理 %s", proxy)
        return proxy
    return None


async def _httpx_get_with_retry(
    client: httpx.AsyncClient,
    url: str,
    *,
    retries: int = UK_HTTP_RETRIES,
    **kwargs: Any,
) -> httpx.Response:
    """带退避重试的 GET（针对本机网络对 gov.uk / Azure Blob 的**间歇性**连接重置）。

    实测同一 URL 连续两次请求可能一次 ConnectError、一次 200 —— 属环境层不稳定，
    非上游拒绝。原实现「一次失败即整源 FAIL」（本轮 uk 即因此 1 row error 判 FAIL）。
    这里只对**传输层异常**做指数退避重试；4xx/5xx 是确定响应，直接抛出不重试。

    注意：httpx 非流式 GET 在返回前已读完整包体，响应离开 client 上下文后仍可用。
    """
    last_exc: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            resp = await client.get(url, **kwargs)
            resp.raise_for_status()
            return resp
        except httpx.HTTPStatusError:
            raise
        except (httpx.TransportError, httpx.TimeoutException, httpx.HTTPError) as exc:
            last_exc = exc
            if attempt < retries:
                wait = min(2.0 * (2 ** (attempt - 1)), 20.0)
                logger.warning(
                    "UK: GET %s 传输层失败(%s)，第 %d/%d 次重试（退避 %.0fs）",
                    url,
                    type(exc).__name__,
                    attempt,
                    retries,
                    wait,
                )
                await asyncio.sleep(wait)
    raise last_exc if last_exc else RuntimeError(f"UK: GET {url} failed")


# ── 辅助函数 ────────────────────────────────────────────────────────────


def _make_row_hash(*parts: str) -> str:
    return hashlib.md5("|".join(parts).encode()).hexdigest()[:16]


async def _file_changed(client: httpx.AsyncClient, url: str, conn: Any, cache_key: str) -> bool:
    """用 HEAD 请求检查远程文件是否变更（基于 ETag/Last-Modified）。"""
    try:
        head_resp = await client.head(url, follow_redirects=True)
        head_resp.raise_for_status()
    except Exception:
        logger.debug("HEAD request failed for %s, assuming changed", url)
        return True

    etag = head_resp.headers.get("etag", "")
    last_mod = head_resp.headers.get("last-modified", "")

    cached = conn.execute("SELECT etag, last_modified FROM _uk_cache WHERE key = ?", (cache_key,)).fetchone()

    if cached and cached[0] == etag and cached[1] == last_mod:
        return False  # unchanged

    # update cache
    conn.execute(
        "INSERT OR REPLACE INTO _uk_cache (key, etag, last_modified, updated_at) VALUES (?, ?, ?, ?)",
        (cache_key, etag, last_mod, datetime.now(timezone.utc).isoformat()),
    )
    conn.commit()
    return True


def _parse_date_cell(cell_value: Any) -> str | None:
    """解析 Excel 日期单元格为 YYYY-MM-DD。"""
    if cell_value is None:
        return None
    if isinstance(cell_value, datetime):
        return cell_value.strftime("%Y-%m-%d")
    if isinstance(cell_value, str):
        # Try common formats
        for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%b-%y", "%d-%b-%Y"):
            try:
                return datetime.strptime(cell_value.strip(), fmt).strftime("%Y-%m-%d")
            except ValueError:
                continue
    return None


def _safe_int(v: Any) -> int | None:
    if v is None:
        return None
    try:
        return int(float(v))
    except (ValueError, TypeError):
        return None


def _safe_float(v: Any) -> float | None:
    if v is None:
        return None
    try:
        return float(v)
    except (ValueError, TypeError):
        return None


# ── 主函数 ──────────────────────────────────────────────────────────────


async def fetch_uk_data(source_db_path: str, full_refresh: bool = False) -> dict[str, int]:
    """从 AHDB + Defra 拉取英国数据并写入源 DB。

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    conn = connect(source_db_path)
    conn.execute("PRAGMA foreign_keys=ON")

    # 三个子写入均使用 INSERT OR REPLACE（upsert 覆盖），全量刷新前先备份（铁律）
    if full_refresh:
        backup_db(source_db_path, "uk_full_refresh")

    # ensure cache table
    conn.execute(
        "CREATE TABLE IF NOT EXISTS _uk_cache (key TEXT PRIMARY KEY, etag TEXT, last_modified TEXT, updated_at TEXT)"
    )
    conn.commit()

    total_inserted = 0
    total_skipped = 0
    total_errors = 0

    # 2026-09-14: 连接策略自适应——gov.uk/Azure Blob 在本机网络下偶发被重置，
    # 原固定直连实现会在 Defra 步骤整体抛 TransportError → 整源判 FAIL。
    proxy = await _resolve_httpx_proxy()
    async with httpx.AsyncClient(proxy=proxy, **_httpx_client_kwargs()) as client:
        # AHDB Deadweight Prices
        try:
            ins, skp, err = await _fetch_ahdb_deadweight(conn, client, full_refresh)
            total_inserted += ins
            total_skipped += skp
            total_errors += err
        except Exception as e:
            logger.exception("AHDB deadweight fetch failed: %s", e)
            total_errors += 1

        # AHDB Retail Prices
        try:
            ins, skp, err = await _fetch_ahdb_retail(conn, client, full_refresh)
            total_inserted += ins
            total_skipped += skp
            total_errors += err
        except Exception as e:
            logger.exception("AHDB retail fetch failed: %s", e)
            total_errors += 1

        # Defra Slaughter
        try:
            ins, skp, err = await _fetch_defra_slaughter(conn, client, full_refresh)
            total_inserted += ins
            total_skipped += skp
            total_errors += err
        except Exception as e:
            logger.exception("Defra slaughter fetch failed: %s", e)
            total_errors += 1

    conn.close()
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


# ── AHDB Deadweight Prices ──────────────────────────────────────────────


# AHDB 新格式 regional series 表中的 breed / region 用全称，库内用缩写
_AHDB_BREED_MAP = {
    "Steers": "STEER",
    "Heifers": "HEIFER",
    "Young bulls": "YOUNG_BULL",
    "Cows": "COW",
}
_AHDB_REGION_MAP = {
    "Southern": "STH",
    "Central": "CTL",
    "Northern": "NTH",
    "Scotland": "SCT",
    "England and Wales": "EW",
    "Great Britain": "GB",
}


async def _fetch_ahdb_deadweight(conn: Any, client: httpx.AsyncClient, full_refresh: bool) -> tuple[int, int, int]:
    """下载 AHDB 周度 deadweight cattle prices Excel 并写入。

    兼容性说明（2026-08 改版）：
      旧格式：第一个 sheet 即时间序列，date 在首列。
      新格式：第一个 sheet 为 'Latest week' 摘要（无时间序列）；真实周度序列在
      'Steers/Heifers/Young bulls/Cows regional series' 四个 sheet 中，
      结构 = 行1-6 元数据、行7 表头（Week ending / Category / Region /
      Overall price / Overall number / 各 Europ 等级列）、行8+ 数据，date 在 B 列。
    本函数按新格式解析，并保留增量 upsert 以兼容历史数据。
    """
    changed = await _file_changed(client, AHDB_DEADWEIGHT_WEEKLY, conn, "uk_deadweight")
    if not changed and not full_refresh:
        logger.info("AHDB deadweight: file unchanged, skipping")
        return 0, 1, 0

    inserted = 0
    now_iso = datetime.now(timezone.utc).isoformat()

    # 获取已有数据的唯一键（增量去重）
    existing: set[tuple[str, str, str, str]] = set()
    if not full_refresh:
        cur = conn.execute("SELECT date, breed, europ_grade, region FROM uk_deadweight_prices")
        for r in cur:
            existing.add((r[0], r[1], r[2], r[3]))

    # 下载 Excel
    resp = await _httpx_get_with_retry(client, AHDB_DEADWEIGHT_WEEKLY)
    resp.raise_for_status()

    wb = openpyxl.load_workbook(io.BytesIO(resp.content), data_only=True)

    series_sheets = [s for s in wb.sheetnames if "regional series" in s]
    if not series_sheets:
        # 兼容回退：若没有 regional series sheet，退化为旧格式（首 sheet 首列 date）
        series_sheets = [wb.sheetnames[0]]

    for sn in series_sheets:
        ws = wb[sn]
        # 解析表头（行7）：定位关键列与各 Europ 等级列
        hdr = [ws.cell(row=7, column=j + 1).value for j in range(ws.max_column)]
        date_col = breed_col = region_col = overall_price_col = overall_num_col = None
        grade_cols: list[tuple[int, str]] = []
        for j, h in enumerate(hdr):
            if h is None:
                continue
            hs = str(h).strip().lower()
            if hs == "week ending":
                date_col = j
            elif hs == "category":
                breed_col = j
            elif hs == "region":
                region_col = j
            elif "overall" in hs and "price" in hs:
                overall_price_col = j
            elif "overall" in hs and "number" in hs:
                overall_num_col = j
            elif date_col is not None and breed_col is not None and region_col is not None:
                # 其余非保留列视为 Europ 等级列（如 -U3 / R4L / O+4H）
                grade_cols.append((j, str(h).strip()))

        if date_col is None or breed_col is None or region_col is None:
            logger.warning("AHDB deadweight sheet %s: missing key columns, skip", sn)
            continue

        for r in range(8, ws.max_row + 1):
            dv = ws.cell(row=r, column=date_col + 1).value
            if not isinstance(dv, datetime):
                continue
            date_str = dv.strftime("%Y-%m-%d")
            breed_raw = ws.cell(row=r, column=breed_col + 1).value
            region_raw = ws.cell(row=r, column=region_col + 1).value
            if not breed_raw or not region_raw:
                continue
            breed = _AHDB_BREED_MAP.get(str(breed_raw).strip(), str(breed_raw).strip().upper())
            region = _AHDB_REGION_MAP.get(str(region_raw).strip(), str(region_raw).strip().upper())

            # Overall 行（europ_grade = ALL）
            op = (
                _safe_float(ws.cell(row=r, column=overall_price_col + 1).value)
                if overall_price_col is not None
                else None
            )
            on = _safe_int(ws.cell(row=r, column=overall_num_col + 1).value) if overall_num_col is not None else None
            if op is not None:
                key = (date_str, breed, "ALL", region)
                if key not in existing:
                    conn.execute(
                        """INSERT OR REPLACE INTO uk_deadweight_prices
                           (date, breed, europ_grade, region, freq, price_p_per_kg, head_count,
                            source_file, created_at)
                           VALUES (?, ?, ?, ?, 'weekly', ?, ?, 'weekly_deadweight', ?)""",
                        (date_str, breed, "ALL", region, op, on, now_iso),
                    )
                    inserted += 1

            # 各 Europ 等级列
            for gj, gcode in grade_cols:
                gv = _safe_float(ws.cell(row=r, column=gj + 1).value)
                if gv is None:
                    continue
                key = (date_str, breed, gcode, region)
                if key not in existing:
                    conn.execute(
                        """INSERT OR REPLACE INTO uk_deadweight_prices
                           (date, breed, europ_grade, region, freq, price_p_per_kg, head_count,
                            source_file, created_at)
                           VALUES (?, ?, ?, ?, 'weekly', ?, NULL, 'weekly_deadweight', ?)""",
                        (date_str, breed, gcode, region, gv, now_iso),
                    )
                    inserted += 1

    conn.commit()
    logger.info("AHDB deadweight: inserted=%d", inserted)
    return inserted, 0, 0


# ── AHDB Retail Prices ──────────────────────────────────────────────────


async def _fetch_ahdb_retail(conn: Any, client: httpx.AsyncClient, full_refresh: bool) -> tuple[int, int, int]:
    """下载 AHDB 超市零售价格 Excel 并写入。

    新格式：'Beef cuts' / 'Lamb cuts' / 'Pork cuts' 三个 sheet，
    结构 = 行1-6 元数据、行7 表头（Week ending + 各切块名）、行8 空、行9+ 数据，
    date 在 B 列，各切块价格（AHDB 声明单位 = Pence per kilo）在后续列。
    库列 price_gbp_per_kg 语义为 £/kg，故将源值除以 100 转换。
    """
    changed = await _file_changed(client, AHDB_RETAIL_WEEKLY, conn, "uk_retail")
    if not changed and not full_refresh:
        logger.info("AHDB retail: file unchanged, skipping")
        return 0, 1, 0

    inserted = 0
    now_iso = datetime.now(timezone.utc).isoformat()

    existing: set[tuple[str, str]] = set()
    if not full_refresh:
        cur = conn.execute("SELECT date, cut_name FROM uk_retail_prices")
        for r in cur:
            existing.add((r[0], r[1]))

    resp = await _httpx_get_with_retry(client, AHDB_RETAIL_WEEKLY)
    resp.raise_for_status()

    wb = openpyxl.load_workbook(io.BytesIO(resp.content), data_only=True)

    cut_sheets = [s for s in wb.sheetnames if "cuts" in s]
    if not cut_sheets:
        cut_sheets = [wb.sheetnames[0]]

    for sn in cut_sheets:
        ws = wb[sn]
        hdr = [ws.cell(row=7, column=j + 1).value for j in range(ws.max_column)]
        date_col = None
        cut_cols: list[tuple[int, str]] = []
        for j, h in enumerate(hdr):
            if h is None:
                continue
            hs = str(h).strip().lower()
            if hs == "week ending":
                date_col = j
            else:
                cut_cols.append((j, re.sub(r"\s+", " ", str(h).strip())))
        if date_col is None:
            logger.warning("AHDB retail sheet %s: no 'Week ending' col, skip", sn)
            continue

        for r in range(8, ws.max_row + 1):
            dv = ws.cell(row=r, column=date_col + 1).value
            if not isinstance(dv, datetime):
                continue
            date_str = dv.strftime("%Y-%m-%d")
            for cj, cut_name in cut_cols:
                price_p = _safe_float(ws.cell(row=r, column=cj + 1).value)
                # 源表格对未报价的周填 0（实测 Lamb shanks 74 周 / Pork ribs 25 周在
                # 2019-2023 期间为 0）：0 不是真实价格而是"无数据"占位，写入会污染量级
                # （test_uk_retail_price_magnitude 守卫 [1,200] £/kg）且与"禁止合成/兜底值"
                # 的数据治理原则冲突 → 跳过非正值。
                if price_p is None or price_p <= 0:
                    continue
                key = (date_str, cut_name)
                if key in existing:
                    continue
                conn.execute(
                    """INSERT OR REPLACE INTO uk_retail_prices
                       (date, cut_name, freq, price_gbp_per_kg, source_file, created_at)
                       VALUES (?, ?, 'weekly', ?, 'supermarket_prices', ?)""",
                    (date_str, cut_name, price_p / 100.0, now_iso),
                )
                inserted += 1

    conn.commit()
    logger.info("AHDB retail: inserted=%d", inserted)
    return inserted, 0, 0


# ── Defra Slaughter Statistics ──────────────────────────────────────────


async def _fetch_defra_slaughter(conn: Any, client: httpx.AsyncClient, full_refresh: bool) -> tuple[int, int, int]:
    """从 GOV.UK 页面解析最新 Defra slaughter CSV URL 并下载写入。"""

    inserted = 0
    now_iso = datetime.now(timezone.utc).isoformat()

    existing: set[tuple[str, str]] = set()
    if not full_refresh:
        cur = conn.execute("SELECT date, category FROM uk_slaughterings")
        for r in cur:
            existing.add((r[0], r[1]))

    # Step 1: 从 GOV.UK 页面提取最新 CSV URL
    resp = await _httpx_get_with_retry(client, DEFRA_SLAUGHTER_PAGE)
    resp.raise_for_status()
    page_html = resp.text

    # 匹配 .csv 文件链接
    csv_pattern = re.compile(
        r'https?://assets\.publishing\.service\.gov\.uk/[^\s"\']+?livestockslaughter[^\s"\']*?\.csv'
    )
    matches = csv_pattern.findall(page_html)
    if not matches:
        logger.warning("Defra: no CSV URL found on slaughter page")
        return 0, 0, 0

    csv_url = matches[0]
    logger.info("Defra slaughter CSV URL: %s", csv_url)

    # 文件变更检测
    changed = await _file_changed(client, csv_url, conn, "uk_slaughter")
    if not changed and not full_refresh:
        logger.info("Defra slaughter: file unchanged, skipping")
        return 0, 1, 0

    # Step 2: 下载 CSV
    csv_resp = await _httpx_get_with_retry(client, csv_url)
    csv_resp.raise_for_status()

    # Step 3: 解析 CSV（简单行解析）
    lines = csv_resp.text.strip().split("\n")
    if len(lines) < 2:
        logger.warning("Defra CSV too short")
        return 0, 0, 0

    # 表头行
    header = [h.strip().strip('"').lower() for h in lines[0].split(",")]

    # 尝试找到关键列索引
    def _col_idx(*names: str) -> int:
        for n in names:
            try:
                return header.index(n)
            except ValueError:
                continue
        return -1

    month_idx = _col_idx("month")
    category_idx = _col_idx("category")
    value_idx = _col_idx("value")
    data_type_idx = _col_idx("data_type")
    country_idx = _col_idx("country")
    unit_idx = _col_idx("unit")

    if month_idx < 0 or category_idx < 0:
        logger.warning("Defra CSV: missing required columns, header=%s", header)
        return 0, 0, 0

    # 只处理 cattle 相关类别
    CATTLE_CATEGORIES = {
        "steers",
        "heifers",
        "young bulls",
        "cows",
        "adult bulls",
        "calves",
        "prime cattle",
        "adult cattle",
        "steer",
        "heifer",
        "young_bull",
        "adult_bull",
        "cow",
    }

    for line in lines[1:]:
        parts = [p.strip().strip('"') for p in line.split(",")]
        if len(parts) < max(month_idx, category_idx, value_idx) + 1:
            continue

        month_raw = parts[month_idx]
        category_raw = parts[category_idx].lower()
        value_raw = parts[value_idx] if value_idx >= 0 else "0"
        data_type_raw = parts[data_type_idx] if data_type_idx >= 0 else "slaughter"
        country_raw = parts[country_idx] if country_idx >= 0 else "UK"
        unit_raw = parts[unit_idx] if unit_idx >= 0 else ""

        if category_raw not in CATTLE_CATEGORIES:
            continue

        # 解析月份格式: "Jan-23" → "2023-01-01"
        date_str = _parse_defra_month(month_raw)
        if date_str is None:
            continue

        # 未来日期守卫（审计 #18 复发防护）：上游不可能发布未来月份。
        # 2026-08 实测 Defra CSV 月份只到 Jul-26；若出现 date > today 的行，跳过并告警。
        if date_str > datetime.now(timezone.utc).strftime("%Y-%m-%d"):
            logger.warning(
                "Defra slaughter: skipping future-dated row %s (category=%s) — likely upstream/parse misalignment",
                date_str,
                category_raw,
            )
            continue

        key = (date_str, category_raw)
        if key in existing:
            continue

        val = _safe_float(value_raw)
        if val is None:
            continue

        # 根据 unit 判断是 head_count / production_kt / 胴体重（量纲修复 2026-08-27）：
        #   - "thousand head" → head_count = 实际头数 = val × 1000（Defra 机器可读 CSV 为千头）
        #   - "thousand tonnes"/"kt" → production_kt = val / 1000
        #   - "kg/head"（dressed_carcasse_weight）→ 每头胴体重，不是头数，head_count 置 NULL
        #   - 其它未知单位 → 保守保持原值（不盲改）
        unit_l = unit_raw.lower()
        is_tonnes = "tonne" in unit_l or "kt" in unit_l
        is_kg_head = "kg/head" in unit_l or "kg head" in unit_l or unit_l == "kg"
        if is_tonnes:
            head_count = None
            production_kt = val / 1000
        elif is_kg_head:
            head_count = None
            production_kt = None
        elif "head" in unit_l:
            head_count = int(round(val * 1000))
            production_kt = None
        else:
            head_count = int(val) if val == int(val) else val
            production_kt = None

        conn.execute(
            """INSERT OR REPLACE INTO uk_slaughterings
               (date, category, region, data_type, head_count, production_kt,
                source_file, created_at)
               VALUES (?, ?, ?, ?, ?, ?, 'uk_slaughterings', ?)""",
            (
                date_str,
                category_raw,
                country_raw,
                data_type_raw,
                head_count,
                production_kt,
                now_iso,
            ),
        )
        inserted += 1

    conn.commit()
    logger.info("Defra slaughter: inserted=%d", inserted)
    return inserted, 0, 0


def _parse_defra_month(month_raw: str) -> str | None:
    """'Jan-23' → '2023-01-01'"""
    month_raw = month_raw.strip()
    month_map = {
        "jan": "01",
        "feb": "02",
        "mar": "03",
        "apr": "04",
        "may": "05",
        "jun": "06",
        "jul": "07",
        "aug": "08",
        "sep": "09",
        "oct": "10",
        "nov": "11",
        "dec": "12",
    }
    match = re.match(r"([A-Za-z]{3})-(\d{2})", month_raw)
    if not match:
        return None
    mmm, yy = match.group(1).lower(), match.group(2)
    if mmm not in month_map:
        return None
    year = f"20{yy}" if int(yy) < 70 else f"19{yy}"
    return f"{year}-{month_map[mmm]}-01"


# ── 测试入口 ────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import sys

    db_path = sys.argv[1] if len(sys.argv) > 1 else "data/cattle_global/cattle_uk.db"

    async def _main():
        result = await fetch_uk_data(db_path, full_refresh=False)
        print(f"UK fetch result: {result}")

    asyncio.run(_main())
