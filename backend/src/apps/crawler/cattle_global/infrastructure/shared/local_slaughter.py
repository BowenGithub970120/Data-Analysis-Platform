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
import os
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
    # 年/月提取（支持 YYYY-MM / MM-YYYY / YYYYMM / 仅年）。
    # 原实现用 `[-\/](\d{1,2})[-\/]` 要求月份两侧都有分隔符，导致裸年-月
    # （如 2025-02）无法识别月份、统统落到 1 月 —— 会污染所有月度真实数据。
    ym = re.search(r"(\d{4})[-/](\d{1,2})", s)  # 2025-03 / 2025/03
    if ym:
        return f"{ym.group(1)}-{int(ym.group(2)):02d}-01"
    ym = re.search(r"(\d{1,2})[-/](\d{4})", s)  # 03-2025 / 03/2025
    if ym:
        return f"{ym.group(2)}-{int(ym.group(1)):02d}-01"
    ym = re.search(r"(\d{4})(\d{2})", s)  # 202503
    if ym:
        return f"{ym.group(1)}-{ym.group(2)}-01"
    y = re.search(r"(\d{4})", s)  # 仅年
    if y:
        return f"{y.group(1)}-01-01"
    return None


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
        try:
            ws = wb.active
            rows = list(ws.iter_rows(values_only=True))
        finally:
            wb.close()  # 释放文件句柄，否则 Windows 下下方 unlink 会因文件被占用而失败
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


def _read_local_file(path: str) -> tuple[list[str], list[dict[str, str]]]:
    """读取本地 CSV/XLSX 数据文件（用户手动下载的官方 SIAP/SENASICA 数据）。"""
    if not os.path.exists(path):
        return [], []
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError as exc:  # noqa: BLE001
        logger.debug("local_slaughter: 读取本地文件失败 %s: %s", path, exc)
        return [], []
    if path.lower().endswith((".xlsx", ".xls")):
        return _iter_rows_xlsx(data)
    return _iter_rows_csv(data)


def _iter_local_dir(dir_path: str) -> tuple[list[str], list[dict[str, str]]]:
    """读取目录下第一个可解析的 CSV/XLSX 数据文件。"""
    if not os.path.isdir(dir_path):
        return [], []
    for name in sorted(os.listdir(dir_path)):
        if name.lower().endswith((".csv", ".xlsx", ".xls")):
            headers, rows = _read_local_file(os.path.join(dir_path, name))
            if rows:
                return headers, rows
    return [], []


def _looks_like_html(data: bytes) -> bool:
    """判断响应体是否为 HTML 页面（官方统计索引页），而非 CSV/XLSX 数据文件。"""
    head = data[:512].lstrip().lower()
    return head.startswith(b"<!doctype html") or head.startswith(b"<html")


def _conflict_target(conn: sqlite3.Connection, table: str, geo_column: str) -> str | None:
    """从表真实 UNIQUE 约束推导 ON CONFLICT 目标列（逗号分隔）；无 UNIQUE 返回 None。

    不同源表的唯一键形态不同（墨西哥 mexico_slaughter 含 source，巴拉圭
    paraguay_slaughter 不含），硬编码会与 DDL 不一致并触发
    "ON CONFLICT clause does not match any PRIMARY KEY or UNIQUE constraint"。
    从 schema 动态发现冲突目标，对各方言稳健且不改既有写入语义。
    """
    # 表名来自内部配置（非用户输入），但 PRAGMA 不接受 ? 绑定参数，故需插值；
    # 先做标识符白名单校验，杜绝注入（与既有 INSERT INTO {table} 同口径）。
    if not table or not table.replace("_", "").isalnum():
        return None
    try:
        for row in conn.execute(f"PRAGMA index_list({table})").fetchall():
            # PRAGMA index_list 行: (seq, name, unique, origin, partial)
            is_unique = bool(row[2]) if len(row) > 2 else bool(row[1])
            if not is_unique:
                continue
            idx_name = row[1]
            if not idx_name or not idx_name.replace("_", "").isalnum():
                continue
            cols = [c[2] for c in conn.execute(f"PRAGMA index_info({idx_name})").fetchall()]
            if cols:
                return ", ".join(cols)
    except Exception as exc:  # noqa: BLE001
        logger.debug("local_slaughter: 发现 UNIQUE 约束失败: %s", exc)
    return None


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

    # 本地数据目录（用户手动下载的官方 SIAP/SENASICA 数据）优先于 HTTP 候选：
    # 把官方 Excel/CSV 放到该目录后跑 fetch mexico 即可接入真实源（沙箱无官方 REST API）。
    candidates = list(candidate_urls)
    local_dir = os.getenv("MEXICO_SIAP_DATA_DIR", "").strip()
    if local_dir and os.path.isdir(local_dir):
        candidates.insert(0, local_dir)

    for url in candidates:
        # 本地文件/目录：官方数据已下载到本地，直接读盘（不走 HTTP/代理）。
        if os.path.exists(url):
            if os.path.isdir(url):
                headers, rows = _iter_local_dir(url)
            else:
                headers, rows = _read_local_file(url)
            if rows:
                break
            logger.info("%s: 本地路径 %s 无可解析数据，跳过", source_label, url)
            continue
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
        # 冲突目标列优先取表的真实 UNIQUE 约束（见 _conflict_target），与 DDL 严格一致；
        # 退化时用旧硬编码（含 source）兜底，保持历史行为。
        conflict_cols = _conflict_target(conn, table, geo_column) or (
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
