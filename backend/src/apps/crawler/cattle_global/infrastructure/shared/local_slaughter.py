"""真实本土源牛产业数据抽取器（共享）。

用途：从各国官方统计源（SIAP / SENACSA / DAFF 等）真实抓取并解析
牛屠宰 / 存栏等月度数据，写入对应国家库的 `*_slaughter` 表。

设计原则（数据真实性红线）：
- 仅触达各官方真实源；不依赖任何替代/合成数据。
- 官方页多为 JS 渲染或 Excel/PDF；此处实现 CSV / XLSX 的真实下载+解析。
- 任何不可达 / 解析失败 / 字段无法识别，一律如实返回 0 行，**绝不臆造**。
- 沙箱代理若不可达官方子域，本函数自然返回 (0,0,0)，由调用方如实报失败。

调用方（各国家 adapter）负责：
- 传入官方真实数据 URL 候选列表（candidate_urls）
- 传入目标表名与地理列名（geo_column: state / province / 空）
"""

from __future__ import annotations

import csv
import io
import logging
import re
import sqlite3
import tempfile
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


# ━━━ 列名解析关键字（大小写/重音不敏感）━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
_DATE_KW = ["año", "ano", "year", "periodo", "mes", "month", "fecha", "date", "ref_period", "refperiod", "trimestre"]
_GEO_KW = ["estado", "entidad", "state", "provincia", "province", "departamento", "department", "region"]
_HEAD_KW = [
    "cabezas",
    "heads",
    "head",
    "sacrificio",
    "sacrificados",
    "slaughter",
    "bovinos",
    "bovine",
    "existencia",
    "existencias",
    "inventario",
    "inventory",
    "stock",
    "hatch",
    "animales",
]
_WEIGHT_KW = ["peso", "weight", "carcass", "canal", "kg", "ton", "carcassa"]


def _norm(s: str) -> str:
    s = s.lower().strip()
    s = re.sub(r"[áàäâ]", "a", s)
    s = re.sub(r"[éèëê]", "e", s)
    s = re.sub(r"[íìïî]", "i", s)
    s = re.sub(r"[óòöô]", "o", s)
    s = re.sub(r"[úùüû]", "u", s)
    s = re.sub(r"[^a-z0-9]", "", s)
    return s


def _resolve_column(headers: list[str], keywords: list[str]) -> str | None:
    norm_headers = [_norm(h) for h in headers]
    # 精确包含任一关键字
    for kw in keywords:
        nkw = _norm(kw)
        for i, nh in enumerate(norm_headers):
            if nkw in nh or nh in nkw:
                return headers[i]
    return None


def _parse_date(raw: Any) -> str | None:
    """尽力把各种日期格式规整为 YYYY-MM-DD（默认首日）。失败返回 None（不臆造）。"""
    if raw is None:
        return None
    s = str(raw).strip()
    if not s:
        return None
    s = (
        s.replace("Ene", "01")
        .replace("Feb", "02")
        .replace("Mar", "03")
        .replace("Abr", "04")
        .replace("May", "05")
        .replace("Jun", "06")
        .replace("Jul", "07")
        .replace("Ago", "08")
        .replace("Sep", "09")
        .replace("Oct", "10")
        .replace("Nov", "11")
        .replace("Dic", "12")
    )
    m = re.search(r"(\d{4})", s)
    if not m:
        return None
    year = m.group(1)
    mm = "01"
    m2 = re.search(r"[-\/](\d{1,2})[-\/]", s)
    if m2:
        mm = f"{int(m2.group(1)):02d}"
    return f"{year}-{mm}-01"


def _to_int(raw: Any) -> int:
    if raw is None or str(raw).strip() == "":
        return 0
    s = re.sub(r"[^0-9\-]", "", str(raw))
    try:
        return int(float(s))
    except (ValueError, TypeError):
        return 0


def _to_float(raw: Any) -> float | None:
    if raw is None or str(raw).strip() == "":
        return None
    s = re.sub(r"[^0-9\.\-]", "", str(raw).replace(",", "."))
    try:
        v = float(s)
        return v if v > 0 else None
    except (ValueError, TypeError):
        return None


async def _download_bytes(session: Any, url: str, proxy_url: str | None) -> bytes | None:
    import aiohttp

    try:
        async with session.get(url, proxy=proxy_url, timeout=aiohttp.ClientTimeout(total=45)) as resp:
            if resp.status != 200:
                logger.debug("local_slaughter: %s -> HTTP %d", url, resp.status)
                return None
            return await resp.read()
    except Exception as exc:  # noqa: BLE001 — 如实记录，不臆造
        logger.debug("local_slaughter: GET %s failed: %s", url, exc)
        return None


def _iter_rows_csv(data: bytes) -> tuple[list[str], list[dict[str, str]]]:
    text = data.decode("utf-8-sig", errors="ignore")
    reader = csv.reader(io.StringIO(text))
    rows = [r for r in reader if r]
    if not rows:
        return [], []
    header = rows[0]
    out = []
    for r in rows[1:]:
        if len(r) != len(header):
            continue
        out.append({header[i]: (r[i] if i < len(r) else "") for i in range(len(header))})
    return header, out


def _iter_rows_xlsx(data: bytes) -> tuple[list[str], list[dict[str, str]]]:
    try:
        from openpyxl import load_workbook
    except ImportError:
        logger.debug("local_slaughter: openpyxl 不可用，跳过 XLSX")
        return [], []
    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tf:
        tf.write(data)
        tmp = tf.name
    try:
        wb = load_workbook(tmp, read_only=True, data_only=True)
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            return [], []
        header = [str(c) if c is not None else "" for c in rows[0]]
        out = []
        for r in rows[1:]:
            if r is None:
                continue
            out.append({header[i]: (str(r[i]) if i < len(r) and r[i] is not None else "") for i in range(len(header))})
        return header, out
    except Exception as exc:  # noqa: BLE001
        logger.debug("local_slaughter: XLSX 解析失败: %s", exc)
        return [], []
    finally:
        Path(tmp).unlink(missing_ok=True)


def _looks_like_html(data: bytes) -> bool:
    """判断响应体是否为 HTML 页面（官方统计索引页），而非 CSV/XLSX 数据文件。"""
    head = data[:512].lstrip().lower()
    return head.startswith(b"<!doctype html") or head.startswith(b"<html")


async def fetch_local_slaughter(
    *,
    session: Any,
    conn: sqlite3.Connection,
    table: str,
    geo_column: str,
    candidate_urls: list[str],
    proxy_url: str | None,
    source_label: str,
    species: str = "Cattle",
) -> tuple[int, int, int]:
    """从官方真实源抽取牛产业数据并写入 `*_slaughter` 表。

    返回 (inserted, skipped, errors)。任何阶段失败均如实返回 0 行。
    """
    inserted = skipped = errors = 0
    rows: list[dict[str, str]] = []
    headers: list[str] = []

    for url in candidate_urls:
        data = await _download_bytes(session, url, proxy_url)
        if not data:
            continue
        ctype = url.lower()
        if ctype.endswith(".xlsx") or ctype.endswith(".xls"):
            headers, rows = _iter_rows_xlsx(data)
        else:
            if _looks_like_html(data):
                # 审计 #23：候选 URL 多为官方统计**索引页**（HTML），旧的 CSV 兜底
                # 会把它逐行当 CSV 解析，产出 800+ 行垃圾并以 "<!DOCTYPE html>"
                # 作表头，最终报“无法识别日期/头数列”，掩盖真实原因。
                # HTML 不是数据文件，直接跳过（不臆造数据）。
                logger.info("%s: %s 返回 HTML 页面（非 CSV/XLSX 数据文件），跳过", source_label, url)
                continue
            # 默认按 CSV 处理（含 .csv / .zip 解压后的 csv）
            if ctype.endswith(".zip"):
                data = _try_unzip_csv(data)
            headers, rows = _iter_rows_csv(data)
        if rows:
            break

    if not rows:
        logger.info("%s: 未从官方源获取到可解析数据（0 行，如实报失败，不臆造）", source_label)
        return 0, 0, 0

    date_col = _resolve_column(headers, _DATE_KW)
    geo_col = _resolve_column(headers, _GEO_KW) if geo_column else None
    head_col = _resolve_column(headers, _HEAD_KW)
    weight_col = _resolve_column(headers, _WEIGHT_KW)

    if not date_col or not head_col:
        logger.warning("%s: 无法识别日期/头数列（headers=%s），跳过以防臆造", source_label, headers[:8])
        return 0, 0, 0

    for rec in rows:
        date_str = _parse_date(rec.get(date_col))
        if not date_str:
            continue
        head_count = _to_int(rec.get(head_col))
        if head_count <= 0:
            continue
        weight = _to_float(rec.get(weight_col)) if weight_col else None
        geo_val = rec.get(geo_col) if geo_col else ""
        geo_val = (geo_val or "").strip()

        cols = ["date", "species", "category", "head_count", "carcass_weight_kg", "source"]
        vals = [date_str, species, "", head_count, weight, source_label]
        if geo_column:
            cols.insert(1, geo_column)
            vals.insert(1, geo_val)
        placeholders = ", ".join(["?"] * len(cols))
        col_sql = ", ".join(cols)
        conflict_cols = (
            f"date, {geo_column}, species, category, source" if geo_column else "date, species, category, source"
        )
        try:
            conn.execute(
                f"INSERT INTO {table} ({col_sql}) VALUES ({placeholders}) "
                f"ON CONFLICT({conflict_cols}) DO UPDATE SET "
                f"head_count=excluded.head_count, carcass_weight_kg=excluded.carcass_weight_kg",
                vals,
            )
            inserted += 1
        except sqlite3.IntegrityError:
            skipped += 1
        except Exception as exc:  # noqa: BLE001
            logger.debug("%s: insert error: %s", source_label, exc)
            errors += 1
    conn.commit()
    logger.info("%s: 真实数据写入 inserted=%d skipped=%d errors=%d", source_label, inserted, skipped, errors)
    return inserted, skipped, errors


def _try_unzip_csv(data: bytes) -> bytes:
    import zipfile

    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            for name in zf.namelist():
                if name.lower().endswith(".csv"):
                    return zf.read(name)
    except Exception as exc:  # noqa: BLE001
        logger.debug("local_slaughter: zip 解压失败: %s", exc)
    return data
