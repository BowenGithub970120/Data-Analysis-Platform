"""阿根廷 SENASA 数据下载与解析适配器。

数据来源：argentina.gob.ar 公开文件（XLS/XLSX）。
下载方式：HTTP GET → 本地临时文件 → openpyxl/xlrd 解析 → 写入源 DB。

解析后的数据写入 cattle_argentina.db 的 SENASA 相关表：
- senasa_carne_pais
- senasa_carne_rubro_mes
- senasa_crns_operacion_por_especie
- senasa_crns_pais_por_operacion
- senasa_lacteos_pais

迁移自 cattle_global/src/argentina/download_senasa.py。
"""

from __future__ import annotations

import hashlib
import logging
import re
import sqlite3
import tempfile
from pathlib import Path
from typing import Any

import pandas as pd

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import HttpClient

logger = logging.getLogger(__name__)

SOURCE = "argentina_senasa"

# SENASA 文件列表（URL, 文件名, 目标表名, 描述）
SENASA_FILES = [
    # Carnes (beef) exports/imports — .xlsx (较新年份)
    (
        "https://www.argentina.gob.ar/sites/default/files/carn1808.xlsx",
        "carn1808.xlsx",
        "senasa_carne_pais",
        "牛肉贸易(2018)",
    ),
    (
        "https://www.argentina.gob.ar/sites/default/files/crns1808.xlsx",
        "crns1808.xlsx",
        "senasa_crns_pais_por_operacion",
        "牛肉贸易比较(2018)",
    ),
    # Carnes — .xls (历史年份)
    (
        "https://www.argentina.gob.ar/files/carn1712xls",
        "carn1712.xls",
        "senasa_carne_pais",
        "牛肉贸易(2017)",
    ),
    (
        "https://www.argentina.gob.ar/files/crns17122xls",
        "crns1712.xls",
        "senasa_crns_pais_por_operacion",
        "牛肉贸易比较(2017)",
    ),
    (
        "https://www.argentina.gob.ar/files/carn1612xls",
        "carn1612.xls",
        "senasa_carne_pais",
        "牛肉贸易(2016)",
    ),
    (
        "https://www.argentina.gob.ar/files/crns16121xls-4",
        "crns1612.xls",
        "senasa_crns_pais_por_operacion",
        "牛肉贸易比较(2016)",
    ),
    (
        "https://www.argentina.gob.ar/files/carn1512xls",
        "carn1512.xls",
        "senasa_carne_pais",
        "牛肉贸易(2015)",
    ),
    (
        "https://www.argentina.gob.ar/files/crns15122xls-0",
        "crns1512.xls",
        "senasa_crns_pais_por_operacion",
        "牛肉贸易比较(2015)",
    ),
    (
        "https://www.argentina.gob.ar/files/carn1412xls",
        "carn1412.xls",
        "senasa_carne_pais",
        "牛肉贸易(2014)",
    ),
    (
        "https://www.argentina.gob.ar/files/crns14123xls-0",
        "crns1412.xls",
        "senasa_crns_pais_por_operacion",
        "牛肉贸易比较(2014)",
    ),
    (
        "https://www.argentina.gob.ar/files/carn13121xls",
        "carn1312.xls",
        "senasa_carne_pais",
        "牛肉贸易(2013)",
    ),
    (
        "https://www.argentina.gob.ar/files/crns13124xls-0",
        "crns1312.xls",
        "senasa_crns_pais_por_operacion",
        "牛肉贸易比较(2013)",
    ),
    # Lácteos (dairy)
    (
        "https://www.argentina.gob.ar/sites/default/files/lact1808.xlsx",
        "lact1808.xlsx",
        "senasa_lacteos_pais",
        "乳制品贸易(2018)",
    ),
    (
        "https://www.argentina.gob.ar/files/lact1712xls",
        "lact1712.xls",
        "senasa_lacteos_pais",
        "乳制品贸易(2017)",
    ),
    (
        "https://www.argentina.gob.ar/files/lact1612xls",
        "lact1612.xls",
        "senasa_lacteos_pais",
        "乳制品贸易(2016)",
    ),
    (
        "https://www.argentina.gob.ar/files/lact1512xls",
        "lact1512.xls",
        "senasa_lacteos_pais",
        "乳制品贸易(2015)",
    ),
    (
        "https://www.argentina.gob.ar/files/lact14121xls",
        "lact1412.xls",
        "senasa_lacteos_pais",
        "乳制品贸易(2014)",
    ),
    (
        "https://www.argentina.gob.ar/files/lact13121xls",
        "lact1312.xls",
        "senasa_lacteos_pais",
        "乳制品贸易(2013)",
    ),
]

HTTP_TIMEOUT = 120
HTTP_RETRIES = 3
HTTP_DELAY = 1.0


async def fetch_argentina_senasa(source_db_path: str) -> dict:
    """下载 SENASA 牛肉/乳制品 XLS/XLSX 文件并解析写入源 DB。

    流程：
    1. 逐文件下载到临时目录
    2. 用 openpyxl（.xlsx）或 xlrd（.xls）解析
    3. 提取数据行
    4. 按目标表名合并写入 SQLite

    Args:
        source_db_path: 源 DB 路径（cattle_argentina.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    total_inserted = 0
    total_skipped = 0
    total_errors = 0

    conn = sqlite3.connect(source_db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")

    # 确保元数据表
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT,
            PRIMARY KEY (source, dataset, slice_key)
        )
    """)

    client = HttpClient(delay=HTTP_DELAY, max_retries=HTTP_RETRIES, timeout=HTTP_TIMEOUT)

    try:
        for url, fname, target_table, desc in SENASA_FILES:
            # 检查增量
            cur = conn.execute(
                "SELECT completed FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
                (SOURCE, fname, "latest"),
            )
            row = cur.fetchone()
            if row and row[0]:
                logger.debug("SENASA %s: already fetched, skip", fname)
                total_skipped += 1
                continue

            logger.info("SENASA: downloading %s (%s)", fname, desc)

            try:
                # 下载文件
                data = await client.get_bytes(url)
                if len(data) < 500:
                    logger.warning("SENASA %s: file too small (%d bytes), skipping", fname, len(data))
                    total_errors += 1
                    continue

                # 写入临时文件
                suffix = Path(fname).suffix
                with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
                    tmp.write(data)
                    tmp_path = tmp.name

                try:
                    # 解析 Excel
                    rows = _parse_senasa_excel(tmp_path, fname)
                    if not rows:
                        logger.warning("SENASA %s: no data rows parsed", fname)
                        conn.execute(
                            "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,0,datetime('now'))",
                            (SOURCE, fname, "latest"),
                        )
                        conn.commit()
                        continue

                    # 确保目标表存在
                    _ensure_table_dynamic(conn, target_table, rows[0])

                    # 写入数据
                    count = _insert_rows(conn, target_table, rows)
                    conn.execute(
                        "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,?,datetime('now'))",
                        (SOURCE, fname, "latest", count),
                    )
                    conn.commit()
                    total_inserted += count
                    logger.info("SENASA %s: %d rows written to %s", fname, count, target_table)

                finally:
                    # 清理临时文件
                    try:
                        Path(tmp_path).unlink()
                    except OSError:
                        pass

            except Exception as exc:
                logger.warning("SENASA %s: download/parse failed: %s", fname, exc)
                total_errors += 1

    finally:
        conn.close()

    logger.info(
        "SENASA fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted,
        total_skipped,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SENASA XLS/XLSX 解析（独立于 MAGyP，不复用）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _parse_senasa_excel(path: str, fname: str) -> list[dict[str, Any]]:
    """解析 SENASA XLS/XLSX 文件。

    使用 openpyxl（.xlsx）和 xlrd（.xls）独立解析，
    不复用 MAGyP 的解析逻辑。

    SENASA 文件特点：
    - 顶部有标题/说明行
    - 表头行通常在 2-5 行之间
    - 数据包含国家、产品、数量、金额等列
    - 可能有合并单元格

    Args:
        path: Excel 文件路径
        fname: 文件名（用于日志）

    Returns:
        数据行列表
    """
    ext = Path(path).suffix.lower()
    engine = "xlrd" if ext == ".xls" else "openpyxl"

    try:
        # 先读取原始数据用于表头检测
        raw = pd.read_excel(path, engine=engine, header=None)
        logger.debug("SENASA %s: raw shape %s", fname, raw.shape)

        # 检测表头行
        header_row = _detect_senasa_header(raw)
        if header_row is None:
            logger.warning(
                "SENASA %s: could not detect header row, first 5 rows:\n%s",
                fname,
                raw.head(5).to_string(),
            )
            return []

        # 从表头行重建 DataFrame
        data = pd.read_excel(path, engine=engine, header=header_row)
        data = data.dropna(how="all")
        data = data.dropna(axis=1, how="all")

        # 清理列名
        data.columns = [_clean_col_name(str(c)) for c in data.columns]

        # 转换为 dict 列表
        rows: list[dict[str, Any]] = []
        for _, row_data in data.iterrows():
            r: dict[str, Any] = {"_source_file": fname}
            for col in data.columns:
                val = row_data[col]
                if pd.isna(val):
                    continue
                if isinstance(val, (int, float)):
                    r[col] = val
                elif isinstance(val, str):
                    val = val.strip()
                    if val in ("-", "", ".", "..."):
                        continue
                    # 尝试转为数值（处理西班牙语数字格式）
                    try:
                        r[col] = float(val.replace(".", "").replace(",", "."))
                    except ValueError:
                        r[col] = val
                else:
                    r[col] = str(val)

            if len(r) > 1:  # 至少除了 _source_file 外有数据
                rows.append(r)

        return rows

    except Exception as exc:
        logger.warning("SENASA %s: parse error: %s", fname, exc)
        return []


def _detect_senasa_header(raw: pd.DataFrame, max_scan: int = 10) -> int | None:
    """检测 SENASA 文件的表头行。

    SENASA 文件表头特征：
    - 包含关键词：pais, producto, exportacion, importacion, kg, usd, ton
    - 非空单元格较多
    - 字符串类型单元格多

    Args:
        raw: 原始 DataFrame（header=None）
        max_scan: 最大扫描行数

    Returns:
        表头行索引或 None
    """
    header_keywords = {
        "pais",
        "producto",
        "exportacion",
        "exportación",
        "importacion",
        "importación",
        "kg",
        "usd",
        "ton",
        "peso",
        "dolares",
        "dólares",
        "cantidad",
        "valor",
        "rubro",
        "especie",
        "operacion",
        "operación",
        "carne",
        "lacteo",
        "lácteo",
        "mes",
        "año",
    }

    best_row = 0
    best_score = -1

    for i in range(min(max_scan, len(raw))):
        row = raw.iloc[i]
        if row.isna().all():
            continue

        non_null = row.notna().sum()
        str_cells = sum(1 for v in row if isinstance(v, str) and str(v).strip())

        score = non_null * 2 + str_cells

        # 关键词加分
        joined = " ".join(str(v).lower() for v in row if isinstance(v, str)).strip()
        keyword_hits = sum(1 for kw in header_keywords if kw in joined)
        score += keyword_hits * 15

        # 如果下一行有数字数据，加分
        if i + 1 < len(raw):
            next_row = raw.iloc[i + 1]
            numeric_in_next = sum(1 for v in next_row if isinstance(v, (int, float)))
            if numeric_in_next > 0:
                score += numeric_in_next * 3

        if score > best_score:
            best_score = score
            best_row = i

    return best_row if best_score > 2 else None


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 共享工具（独立于 MAGyP）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _clean_col_name(name: str) -> str:
    """清理列名。"""
    name = name.strip()
    name = re.sub(r"^Unnamed:\s*\d+_?", "", name)
    name = re.sub(r"[^\w]+", "_", name)
    name = name.strip("_")
    return name or "col"


def _ensure_table_dynamic(conn: sqlite3.Connection, table_name: str, sample: dict) -> None:
    """基于样本数据动态建表。"""
    cursor = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (table_name,),
    )
    if cursor.fetchone():
        return

    col_defs = []
    for key, val in sample.items():
        col_name = _clean_col_name(key)
        if col_name in ("index", "level_0"):
            continue
        if isinstance(val, (int, float)):
            col_defs.append(f'"{col_name}" REAL')
        else:
            col_defs.append(f'"{col_name}" TEXT')

    col_defs.append('"row_hash" TEXT PRIMARY KEY')
    create_sql = f'CREATE TABLE IF NOT EXISTS "{table_name}" ({", ".join(col_defs)})'
    conn.execute(create_sql)
    conn.commit()


def _insert_rows(conn: sqlite3.Connection, table: str, rows: list[dict]) -> int:
    """批量插入行（含 row_hash 去重）。"""
    count = 0
    for row in rows:
        stable = str(sorted(row.items()))
        rh = hashlib.md5(stable.encode("utf-8")).hexdigest()
        row["row_hash"] = rh

        cols = [c for c in row.keys() if c not in ("index", "level_0")]
        quoted = ", ".join(f'"{c}"' for c in cols)
        placeholders = ", ".join("?" for _ in cols)
        values = tuple(row.get(c) for c in cols)

        try:
            conn.execute(
                f'INSERT OR IGNORE INTO "{table}" ({quoted}) VALUES ({placeholders})',
                values,
            )
            count += 1
        except Exception as exc:
            logger.debug("SENASA insert error: %s", exc)

    conn.commit()
    return count
