"""阿根廷 MAGyP (Ministerio de Agricultura, Ganadería y Pesca) Excel 数据下载适配器。

数据来源：MAGyP 畜牧业 Excel 报告。
下载方式：直接 HTTP 下载 .xlsx/.xls 文件 → 解析 → 写入源 DB。

8 个 Excel 数据源：
1. industry_indicators — 牛只月度指标仪表盘 (1990起)
2. cattle_slaughter — 肉牛屠宰月度统计 (2019-2026)
3. cattle_price — 肉牛当期本币价格
4. monthly_summary — MAG农业与畜牧市场月度总结
5. mercosur_price — Mercosur 阉公牛活重价格
6. international_price — 美国-加拿大-澳大利亚活重价格
7. cattle_indicators — 牛只指标月度 (冗余备份)
8. (循环模式通过 run_all 调度，此处单次拉取)

迁移自 cattle_global/src/argentina/magyp/ (8 文件 ~2,300 行)。
"""

from __future__ import annotations

import hashlib
import logging
import re
import sqlite3
import tempfile
from pathlib import Path
from typing import Any

import aiohttp
import pandas as pd

logger = logging.getLogger(__name__)

SOURCE = "argentina_magyp"

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 8 个 Excel 数据源配置
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

DATA_SOURCES = [
    {
        "key": "industry_indicators",
        "table": "industry_indicators",
        "url": "https://www.magyp.gob.ar/sitio/areas/ss_ganaderia/archivos/Planilla_indicadores_bovinos_desde_1990_MENSUAL.xlsx",
        "cn_name": "行业指标仪表盘（牛只月度指标1990起）",
    },
    {
        "key": "cattle_slaughter",
        "table": "cattle_slaughter",
        "url": "https://www.magyp.gob.ar/sitio/areas/ss_ganaderia/archivos/Faena_bovina_por_categoria_MENSUAL.xlsx",
        "cn_name": "肉牛屠宰月度统计",
    },
    {
        "key": "cattle_price",
        "table": "cattle_price",
        "url": "https://www.magyp.gob.ar/sitio/areas/ss_ganaderia/archivos/Precios_bovinos_MENSUAL.xlsx",
        "cn_name": "肉牛当期本币价格",
    },
    {
        "key": "monthly_summary",
        "table": "monthly_summary",
        "url": "https://www.magyp.gob.ar/sitio/areas/ss_ganaderia/archivos/Resumen_mercado_ganadero_MENSUAL.xlsx",
        "cn_name": "MAG农业与畜牧市场月度总结",
    },
    {
        "key": "mercosur_price",
        "table": "mercosur_price",
        "url": "https://www.magyp.gob.ar/sitio/areas/ss_ganaderia/archivos/Precios_Mercosur_MENSUAL.xlsx",
        "cn_name": "Mercosur阉公牛活重价格",
    },
    {
        "key": "international_price",
        "table": "international_price",
        "url": "https://www.magyp.gob.ar/sitio/areas/ss_ganaderia/archivos/Precios_internacionales_MENSUAL.xlsx",
        "cn_name": "美国-加拿大-澳大利亚活重价格趋势",
    },
    {
        "key": "cattle_indicators",
        "table": "cattle_indicators",
        "url": "https://www.magyp.gob.ar/sitio/areas/ss_ganaderia/archivos/Indicadores_bovinos_MENSUAL.xlsx",
        "cn_name": "牛只指标月度（冗余备份）",
    },
]

# HTTP 配置
HTTP_TIMEOUT = 60
HTTP_RETRIES = 3
HTTP_DELAY = 2

# 时间列关键词（用于自动识别）
YEAR_KEYS = {"año", "anio", "ano", "year"}
MONTH_KEYS = {"mes", "month"}
DATE_KEYS = {"fecha", "date", "periodo"}


async def fetch_argentina_magyp(source_db_path: str) -> dict:
    """从 MAGyP 下载并解析 Excel 数据写入源 DB。

    流程：逐源下载 Excel → 解析多级表头 → 提取数据行 → 写入 SQLite。
    增量模式：通过 fetch_state 表跳过已完成的数据源。

    Args:
        source_db_path: 源 DB 路径（cattle_argentina.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    total_inserted = 0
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

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept": (
            "application/vnd.ms-excel,"
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,"
            "application/octet-stream,*/*"
        ),
        "Accept-Language": "es-AR,es;q=0.9,en;q=0.8,zh;q=0.7",
    }

    timeout = aiohttp.ClientTimeout(total=HTTP_TIMEOUT)

    try:
        async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
            for src in DATA_SOURCES:
                key = src["key"]
                table_name = src["table"]

                # 检查增量
                cur = conn.execute(
                    "SELECT completed FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
                    (SOURCE, key, "latest"),
                )
                row = cur.fetchone()
                if row and row[0]:
                    logger.debug("MAGyP %s: already fetched, skip", key)
                    continue

                logger.info("MAGyP: downloading %s (%s)", key, src["cn_name"])
                url = src["url"]

                try:
                    # 下载 Excel
                    for attempt in range(HTTP_RETRIES):
                        try:
                            async with session.get(url) as resp:
                                if resp.status != 200:
                                    raise RuntimeError(f"HTTP {resp.status}")
                                content = await resp.read()
                            break
                        except Exception as exc:
                            if attempt == HTTP_RETRIES - 1:
                                raise
                            logger.warning("MAGyP %s: retry %d/%d: %s", key, attempt + 1, HTTP_RETRIES, exc)
                            import asyncio

                            await asyncio.sleep(HTTP_DELAY)

                    # 写入临时文件
                    suffix = ".xlsx" if url.endswith(".xlsx") else ".xls"
                    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
                        tmp.write(content)
                        tmp_path = tmp.name

                    # 解析 Excel
                    rows = _parse_excel(tmp_path, key)
                    Path(tmp_path).unlink()  # 清理临时文件

                    if not rows:
                        logger.warning("MAGyP %s: no data rows parsed", key)
                        conn.execute(
                            "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,0,datetime('now'))",
                            (SOURCE, key, "latest"),
                        )
                        conn.commit()
                        continue

                    # 确保表存在
                    _ensure_table_dynamic(conn, table_name, rows[0])

                    # 写入数据
                    count = _insert_rows(conn, table_name, rows)
                    conn.execute(
                        "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,?,datetime('now'))",
                        (SOURCE, key, "latest", count),
                    )
                    conn.commit()
                    total_inserted += count
                    logger.info("MAGyP %s: done, %d rows", key, count)

                except Exception as exc:
                    logger.error("MAGyP %s: %s", key, exc)
                    total_errors += 1

    finally:
        conn.close()

    logger.info("MAGyP fetch complete: inserted=%d, errors=%d", total_inserted, total_errors)
    return {"inserted": total_inserted, "skipped": 0, "errors": total_errors}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Excel 解析
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _parse_excel(path: str, source_key: str) -> list[dict[str, Any]]:
    """解析 MAGyP Excel 文件，处理多级表头和合并单元格。

    Args:
        path: Excel 文件路径
        source_key: 数据源标识符

    Returns:
        数据行列表（每行为 dict）
    """
    ext = Path(path).suffix.lower()
    engine = "xlrd" if ext == ".xls" else "openpyxl"

    raw = pd.read_excel(path, engine=engine, header=None)
    logger.debug("MAGyP %s: raw shape %s", source_key, raw.shape)

    # 检测表头行
    header_row = _detect_header_row(raw)
    if header_row is None:
        logger.warning("MAGyP %s: could not detect header row", source_key)
        return []

    # 从表头行开始重建 DataFrame
    data = pd.read_excel(path, engine=engine, header=header_row)
    data = data.dropna(how="all")  # 删除全空行
    data = data.dropna(axis=1, how="all")  # 删除全空列

    # 清理列名
    data.columns = [_clean_col_name(str(c)) for c in data.columns]

    # 识别时间列
    time_cols = _detect_time_columns(data)

    # 转换为 dict 列表
    rows = []
    for _, row_data in data.iterrows():
        r: dict[str, Any] = {}
        for col in data.columns:
            val = row_data[col]
            if pd.isna(val):
                continue
            # 数值清理
            if isinstance(val, (int, float)):
                r[col] = val
            elif isinstance(val, str):
                val = val.strip()
                if val in ("-", "", "."):
                    continue
                # 尝试转为数值
                try:
                    r[col] = float(val.replace(".", "").replace(",", "."))
                except ValueError:
                    r[col] = val
            else:
                r[col] = str(val)

        if r:
            # 添加时间列
            for tc in time_cols:
                if tc in data.columns:
                    r[f"_{tc}_zh"] = _translate_time_value(str(row_data[tc]))
            rows.append(r)

    return rows


def _detect_header_row(raw: pd.DataFrame, max_scan: int = 12) -> int | None:
    """自动检测表头行。"""
    best_row = 0
    best_score = -1
    rows = min(max_scan, len(raw))
    for i in range(rows):
        row = raw.iloc[i]
        non_null = row.notna().sum()
        str_cells = sum(1 for v in row if isinstance(v, str) and str(v).strip())
        score = non_null * 2 + str_cells
        joined = " ".join(str(v).lower() for v in row if isinstance(v, str)).strip()
        if any(k in joined for k in ("año", "anio", "year", "mes", "fecha", "periodo")):
            score += 10
        if score > best_score:
            best_score = score
            best_row = i
    return best_row if best_score > 2 else None


def _clean_col_name(name: str) -> str:
    """清理列名：去除特殊字符、空白、Unnamed 前缀。"""
    name = name.strip()
    # 去除 Unnamed 前缀
    name = re.sub(r"^Unnamed:\s*\d+_?", "", name)
    # 替换特殊字符
    name = re.sub(r"[^\w\u4e00-\u9fff]+", "_", name)
    name = name.strip("_")
    return name or "col"


def _detect_time_columns(data: pd.DataFrame) -> list[str]:
    """检测 DataFrame 中的时间列。"""
    time_cols = []
    for col in data.columns:
        col_lower = col.lower()
        if any(k in col_lower for k in YEAR_KEYS | MONTH_KEYS | DATE_KEYS):
            time_cols.append(col)
    return time_cols


def _translate_time_value(val: str) -> str:
    """将西班牙语时间值翻译为中文。"""
    es_month_map = {
        "enero": "1月",
        "febrero": "2月",
        "marzo": "3月",
        "abril": "4月",
        "mayo": "5月",
        "junio": "6月",
        "julio": "7月",
        "agosto": "8月",
        "septiembre": "9月",
        "setiembre": "9月",
        "octubre": "10月",
        "noviembre": "11月",
        "diciembre": "12月",
        "ene": "1月",
        "feb": "2月",
        "mar": "3月",
        "abr": "4月",
        "may": "5月",
        "jun": "6月",
        "jul": "7月",
        "ago": "8月",
        "sep": "9月",
        "oct": "10月",
        "nov": "11月",
        "dic": "12月",
    }
    val_lower = val.lower().strip()
    return es_month_map.get(val_lower, val)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 数据库操作
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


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
        # 计算 row_hash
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
            logger.debug("MAGyP insert error: %s", exc)

    conn.commit()
    return count
