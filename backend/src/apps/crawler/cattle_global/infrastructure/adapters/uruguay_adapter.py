"""乌拉圭 INAC (Instituto Nacional de Carnes) 数据爬取适配器。

数据来源：INAC Uruguay 出口/屠宰数据面板。
技术方式：Playwright 浏览器自动化 + requests API 混合。
数据面板：EXPO_P1~P6 (6个出口面板) + FAENA_P1~P7 (7个屠宰面板)。
时间范围：2011-2026。

注意：此 adapter 需要 Playwright 依赖 (playwright + 浏览器驱动)。
如果未安装，将优雅降级为占位模式。

迁移自 cattle_global/src/scrape/scrape_inac.py (1,259 行)。
"""

from __future__ import annotations

import io
import logging
import sqlite3
from typing import Any

from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
)

logger = logging.getLogger(__name__)

SOURCE = "uruguay"

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# INAC 配置
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

API_URL = "https://www.inac.uy/inac/DIAEUtils"
URL_EXPO = "https://www.inac.uy/inac/diae/expo.html"
URL_FAENA = "https://www.inac.uy/inac/diae/faena.html"
DEFAULT_YEARS = range(2011, 2027)
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

# 西班牙语月份映射
MES_MAP: dict[str, int] = {
    "enero": 1,
    "febrero": 2,
    "marzo": 3,
    "abril": 4,
    "mayo": 5,
    "junio": 6,
    "julio": 7,
    "agosto": 8,
    "setiembre": 9,
    "octubre": 10,
    "noviembre": 11,
    "diciembre": 12,
    "ene.": 1,
    "feb.": 2,
    "mar.": 3,
    "abr.": 4,
    "may.": 5,
    "jun.": 6,
    "jul.": 7,
    "ago.": 8,
    "sep.": 9,
    "set.": 9,
    "oct.": 10,
    "nov.": 11,
    "dic.": 12,
}

# 类别/产品类型映射
CATS_MAP = {
    1: "Novillos gordos",
    2: "Vacas gordas",
    3: "Vaquillonas gordas",
    4: "Corderos",
    5: "Equinos",
    6: "Cuero",
    7: "Novillos campo",
    8: "Vaquillonas campo",
    9: "Ovejas",
    10: "Novillo Media Res",
    11: "Vaca Media Res",
}
PTYPE_MAP = {
    1: "En pie",
    2: "Cuarta balanza",
    3: "En gancho",
    4: "USD/Kg",
    5: "En gancho de carniceria",
}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# INAC 表的列名映射
# 这些表在使用外部脚本导入时，表头行中的空单元格被赋值为 col_0, col_1...
# 以下是每个表正确的列名映射 (col_X → 有意义的列名)
# 列名基于 INAC 网站表格的实际表头（通过检查 DB 中第3-5行的数据值推断）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# 各表列名映射: { 表名: [col_0_or_col, col_1, col_2, ...] }
# 映射后的列名使用英文+下划线命名
COLUMN_MAPPINGS: dict[str, list[str]] = {
    # 年度屠宰按部门 —— 表头: Año, Depto, Categoria, Denticion, Cabezas
    "inac_annual_slaughter_faenaxdpto_1991_al_2000": [
        "year",
        "department",
        "category",
        "dentition",
        "head_count",
    ],
    "inac_annual_slaughter_faenaxdpto_2001": [
        "year",
        "department",
        "category",
        "dentition",
        "head_count",
    ],
    "inac_annual_slaughter_faenaxdpto_2002_en_adelante": [
        "year",
        "department",
        "category",
        "dentition",
        "head_count",
    ],
    # 月度屠宰按月按屠宰场 —— 表头: Año, Mes, Establecimiento, Novillos, Vaquillona, Vacas, Terneros, Toros, Total
    "inac_monthly_slaughter_serie_faena": [
        "year",
        "month",
        "establishment",
        "novillos",
        "vaquillona",
        "vacas",
        "terneros",
        "toros",
        "total",
    ],
    # 周度屠宰体重和dressing —— 表头: Ini, Fin, Semana, Año, Trimestre, Mes, Categoria, Establecimiento, Cabezas, Peso en pie, Peso en 3ra, Peso en 4ta, Rendimiento 3ra, Rendimiento 4ta, Dressing
    "inac_weekly_dressing_dcp3_bdd": [
        "start_date",
        "end_date",
        "week_number",
        "year",
        "quarter",
        "month",
        "category",
        "establishment",
        "head_count",
        "live_weight",
        "weight_3rd",
        "weight_4th",
        "yield_3rd",
        "yield_4th",
        "dressing",
    ],
    # 月度体重 —— 表头: Año, Mes, Categoría, Kg en pie, Kg en gancho, Rendimiento %
    "inac_monthly_weights_bovinos": [
        "year",
        "month",
        "category",
        "live_weight_kg",
        "hook_weight_kg",
        "yield_pct",
    ],
    # 周度屠宰牛 —— 表头: (empty), (empty), Novillos, Vacas, Vaquillonas, Terneros, Toros, Total
    # 实际前两列是 Ini/Fin 日期
    "inac_weekly_slaughter_bovinos": [
        "start_date",
        "end_date",
        "novillos",
        "vacas",
        "vaquillonas",
        "terneros",
        "toros",
        "total",
    ],
    # 周度屠宰羊 —— 表头: (empty), (empty), Borregos, Capones, Carneros, Corderos, Ovejas, Total
    "inac_weekly_slaughter_ovinos": [
        "start_date",
        "end_date",
        "borregos",
        "capones",
        "carneros",
        "corderos",
        "ovejas",
        "total",
    ],
    # 动态表格 mica —— 这些是透视表，列名是年份，无法预定义
    # 保持 col_X 但在注释中说明结构
    # 注意：当前 fetch_uruguay 仅爬 EXPO/FAENA 面板，以下两张透视表不再被重采，
    #       其数据来自历史快照，但前端仍在使用，故保留映射：
    "inac_annual_slaughter_tabla_din_mica_1": [],  # 透视表: row_label, year_1, year_2, ...（前端 u12 在用）
    "inac_weekly_dressing_grafico": [],  # 透视表: year/date, rend_4th, rend_3rd, ...（前端 u8 在用）
}

# panel_key → inac_* 表名映射
# 用于 _parse_xlsx 查找 COLUMN_MAPPINGS 和 _ensure_table_dynamic 创建表名
# 确保 adapter 新数据写入已有表（而非创建 expo_p*/faena_p* 新表）
PANEL_TABLE_MAP: dict[str, str] = {
    "EXPO_P1": "inac_exportacion_destino",
    "EXPO_P2": "inac_exportacion_producto",
    "EXPO_P3": "inac_exportacion_exportador",
    "EXPO_P4": "inac_exportacion_mercados",
    "EXPO_P5": "inac_exportacion_evolucion",
    "FAENA_P1": "inac_faena_bovinos_mensual",
    "FAENA_P2": "inac_faena_especie",
    "FAENA_P3": "inac_faena_establecimiento",
    "FAENA_P4": "inac_faena_establecimiento_mes",
    "FAENA_P5": "inac_faena_peso_categoria",
    "FAENA_P6": "inac_faena_peso_especie",
    "FAENA_P7": "inac_faena_edad",
}


async def fetch_uruguay(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 INAC 爬取乌拉圭牛数据并写入源 DB。

    需要 Playwright 依赖。如果不可用，返回占位结果。

    Args:
        source_db_path: 源 DB 路径（cattle_uruguay.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    # 检查 Playwright 可用性
    try:
        from playwright.async_api import async_playwright  # noqa: F401
    except ImportError:
        logger.warning(
            "INAC fetch: Playwright not installed. Install with: pip install playwright && playwright install chromium"
        )
        return {"inserted": 0, "skipped": 0, "errors": 0}

    conn = sqlite3.connect(source_db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA foreign_keys=ON")

    # 确保元数据表
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT,
            PRIMARY KEY (source, dataset, slice_key)
        )
    """)

    total_inserted = 0
    total_errors = 0

    try:
        from playwright.async_api import async_playwright

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                user_agent=UA,
                viewport={"width": 1280, "height": 800},
            )
            page = await context.new_page()

            # ── 爬取 EXPO 面板 (P1~P6) ──
            await page.goto(URL_EXPO, wait_until="networkidle", timeout=30000)
            logger.info("INAC: loaded EXPO page")

            for panel_id in range(1, 7):
                panel_key = f"EXPO_P{panel_id}"
                table_name = PANEL_TABLE_MAP.get(panel_key, f"expo_p{panel_id}")

                if not full_refresh:
                    cur = conn.execute(
                        "SELECT completed FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
                        (SOURCE, panel_key, "latest"),
                    )
                    row = cur.fetchone()
                    if row and row[0]:
                        logger.debug("INAC %s: already fetched, skip", panel_key)
                        continue

                logger.info("INAC: scraping %s", panel_key)
                try:
                    # 点击面板标签
                    tab_selector = f"#tabs-expo-{panel_id}" if panel_id > 1 else "#tabs-expo-1"
                    await page.click(tab_selector)
                    await page.wait_for_timeout(2000)

                    # 下载 XLSX 数据
                    cookies = {c["name"]: c["value"] for c in await context.cookies()}
                    cmdaction = f"expo_{panel_id}"
                    data = await _download_xlsx(cookies, cmdaction)

                    if data:
                        rows = _parse_xlsx(data, table_name)
                        _ensure_table_dynamic(conn, table_name, rows[0] if rows else {"dummy": 0})
                        count = _insert_rows(conn, table_name, rows)
                        conn.execute(
                            "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,?,datetime('now'))",
                            (SOURCE, panel_key, "latest", count),
                        )
                        conn.commit()
                        total_inserted += count
                        logger.info("INAC %s: done, %d rows", panel_key, count)

                except Exception as exc:
                    logger.error("INAC %s: %s", panel_key, exc)
                    total_errors += 1

            # ── 爬取 FAENA 面板 (P1~P7) ──
            await page.goto(URL_FAENA, wait_until="networkidle", timeout=30000)
            logger.info("INAC: loaded FAENA page")

            for panel_id in range(1, 8):
                panel_key = f"FAENA_P{panel_id}"
                table_name = PANEL_TABLE_MAP.get(panel_key, f"faena_p{panel_id}")

                if not full_refresh:
                    cur = conn.execute(
                        "SELECT completed FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
                        (SOURCE, panel_key, "latest"),
                    )
                    row = cur.fetchone()
                    if row and row[0]:
                        logger.debug("INAC %s: already fetched, skip", panel_key)
                        continue

                logger.info("INAC: scraping %s", panel_key)
                try:
                    tab_selector = f"#tabs-faena-{panel_id}" if panel_id > 1 else "#tabs-faena-1"
                    await page.click(tab_selector)
                    await page.wait_for_timeout(2000)

                    cookies = {c["name"]: c["value"] for c in await context.cookies()}
                    cmdaction = f"faena_{panel_id}"
                    data = await _download_xlsx(cookies, cmdaction)

                    if data:
                        rows = _parse_xlsx(data, table_name)
                        _ensure_table_dynamic(conn, table_name, rows[0] if rows else {"dummy": 0})
                        count = _insert_rows(conn, table_name, rows)
                        conn.execute(
                            "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,?,datetime('now'))",
                            (SOURCE, panel_key, "latest", count),
                        )
                        conn.commit()
                        total_inserted += count
                        logger.info("INAC %s: done, %d rows", panel_key, count)

                except Exception as exc:
                    logger.error("INAC %s: %s", panel_key, exc)
                    total_errors += 1

            await browser.close()

    except Exception as exc:
        logger.error("INAC fetch: %s", exc)
        total_errors += 1

    finally:
        try:
            _last = get_last_date(conn, "inac_monthly_slaughter_serie_faena", "year")
            record_fetch_meta(conn, "uruguay", last_date=str(_last) if _last else None, row_count=total_inserted)
        except Exception:
            pass
        conn.close()

    logger.info("INAC fetch complete: inserted=%d, errors=%d", total_inserted, total_errors)
    return {"inserted": total_inserted, "skipped": 0, "errors": total_errors}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 下载 & 解析
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def _download_xlsx(cookies: dict, cmdaction: str) -> bytes | None:
    """使用浏览器 cookies 下载 INAC XLSX 数据。"""
    import aiohttp

    async with aiohttp.ClientSession(headers={"User-Agent": UA}) as session:
        url = f"{API_URL}?cmdaction={cmdaction}&format=xlsx"
        try:
            async with session.get(url, cookies=cookies, timeout=aiohttp.ClientTimeout(total=600)) as resp:
                if resp.status != 200:
                    logger.warning("INAC download %s: HTTP %d", cmdaction, resp.status)
                    return None
                return await resp.read()
        except Exception as exc:
            logger.warning("INAC download %s: %s", cmdaction, exc)
            return None


def _parse_xlsx(data: bytes, table_name: str) -> list[dict[str, Any]]:
    """解析 INAC XLSX 数据为行列表。

    使用 COLUMN_MAPPINGS 为已知表提供有意义的列名，
    替代通用的 col_0, col_1... 命名。

    Args:
        data: XLSX 文件内容
        table_name: 目标表名（如 inac_exportacion_destino），用于查找列名映射

    Returns:
        数据行列表（每行为 dict，键为列名）
    """
    try:
        import openpyxl

        wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
    except ImportError:
        logger.warning("INAC %s: openpyxl not installed", table_name)
        return []

    # 获取该表的列名映射
    col_mapping = COLUMN_MAPPINGS.get(table_name, [])

    rows = []
    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        # 读取所有行
        sheet_rows = list(ws.iter_rows(values_only=True))
        if not sheet_rows:
            continue

        # 找表头行
        header = None
        header_idx = 0
        for i, row in enumerate(sheet_rows):
            if row and any(isinstance(c, str) and len(str(c).strip()) > 1 for c in row if c):
                header = [str(c).strip() if c else f"col_{j}" for j, c in enumerate(row)]
                header_idx = i
                break

        if not header:
            continue

        # 如果有列名映射，替换表头中的 col_X 为有意义的列名
        if col_mapping:
            for j, col_name in enumerate(header):
                if col_name.startswith("col_") or col_name == "":
                    col_idx = int(col_name.split("_")[-1]) if col_name.startswith("col_") else j
                    if col_idx < len(col_mapping):
                        header[j] = col_mapping[col_idx]
                    elif col_idx >= len(col_mapping) and j < len(col_mapping):
                        header[j] = col_mapping[j]

        # 解析数据行
        for row in sheet_rows[header_idx + 1 :]:
            if not row or all(c is None or str(c).strip() in ("", "-") for c in row):
                continue

            r: dict[str, Any] = {}
            for j, col_name in enumerate(header):
                if j < len(row):
                    val = row[j]
                    if val is None:
                        continue
                    val_str = str(val).strip()
                    if val_str in ("-", "", "."):
                        continue
                    # 尝试数值
                    try:
                        r[col_name] = float(val_str.replace(".", "").replace(",", "."))
                    except ValueError:
                        r[col_name] = val_str

            if r:
                r["sheet"] = sheet_name
                rows.append(r)

    return rows


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 数据库操作
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _ensure_table_dynamic(conn: sqlite3.Connection, table_name: str, sample: dict) -> None:
    cursor = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (table_name,),
    )
    if cursor.fetchone():
        return

    col_defs = []
    for key, val in sample.items():
        if isinstance(val, (int, float)):
            col_defs.append(f'"{key}" REAL')
        else:
            col_defs.append(f'"{key}" TEXT')

    col_defs.append('"row_hash" TEXT PRIMARY KEY')
    create_sql = f'CREATE TABLE IF NOT EXISTS "{table_name}" ({", ".join(col_defs)})'
    conn.execute(create_sql)
    conn.commit()


def _insert_rows(conn: sqlite3.Connection, table: str, rows: list[dict]) -> int:
    import hashlib

    count = 0
    for row in rows:
        stable = str(sorted(row.items()))
        rh = hashlib.md5(stable.encode("utf-8")).hexdigest()
        row["row_hash"] = rh

        cols = list(row.keys())
        quoted = ", ".join(f'"{c}"' for c in cols)
        placeholders = ", ".join("?" for _ in cols)
        values = tuple(row.get(c) for c in cols)

        try:
            conn.execute(
                f'INSERT OR IGNORE INTO "{table}" ({quoted}) VALUES ({placeholders})',
                values,
            )
            count += 1
        except Exception:
            logger.exception("Unexpected error in uruguay_adapter")

            pass

    conn.commit()
    return count
