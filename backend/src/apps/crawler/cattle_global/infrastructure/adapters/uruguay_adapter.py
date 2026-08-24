"""乌拉圭 INAC (Instituto Nacional de Carnes) 数据爬取适配器。

数据来源：INAC Uruguay 出口/屠宰数据面板 + 周度 xlsx 直链。
技术方式：周度 xlsx 直链（aiohttp，无需 Playwright）+ 面板抓取（Playwright best-effort）。
数据面板：EXPO_P1~P6 (6个出口面板) + FAENA_P1~P7 (7个屠宰面板)。
时间范围：2011-2026。

注意：
- 周度 xlsx 直链（evolucion-semanal-de-faena.xlsx / serie-semanal-de-dressing.xlsx）
  无需 Playwright，是当前唯一稳定可用的数据通道，始终优先执行。
- INAC 2026 改版后旧版面板 UI（#tabs-expo-* / #tabs-faena-*）已不存在，
  面板抓取会检测到改版并自动跳过（计 skipped），不会拖垮整体超时预算。

迁移自 cattle_global/src/scrape/scrape_inac.py (1,259 行)。
"""

from __future__ import annotations

import io
import logging
import sqlite3
from datetime import datetime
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

# INAC 周度 xlsx 文件（直链，INAC 持续更新文件内容）：
# - evolucion-semanal-de-faena.xlsx: Bovinos/Ovinos 周度屠宰头数（从 2005-01-02 起）
# - serie-semanal-de-dressing.xlsx:   Dressing/出肉率/体重（从 2013-09-22 起）
# 来源：INAC → Información y mercados → Publicaciones → Series → Faena
WEEKLY_FAENA_XLSX = "https://www.inac.uy/innovaportal/file/11998/1/evolucion-semanal-de-faena.xlsx"
WEEKLY_DRESSING_XLSX = "https://www.inac.uy/innovaportal/file/14989/1/serie-semanal-de-dressing.xlsx"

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
        "datasource_info",  # 原 xlsx 最后一列为 Dressing，DB 实际列名为 datasource_info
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


async def _click_panel(page: Any, tab_selector: str, timeout_ms: int = 30000) -> bool:
    """点击面板标签：先等待 selector 出现，再点击；失败重试一次。

    INAC 面板（EXPO/FAENA）点击偶发超时（Page.click: Timeout 30000ms）。
    保持 30s 超时 + 1 次重试；两次均失败返回 False，
    由调用方计入 skipped（周度数据下次还能补），而非 errors。
    """
    for attempt in (1, 2):
        try:
            await page.wait_for_selector(tab_selector, timeout=timeout_ms)
            await page.click(tab_selector, timeout=timeout_ms)
            return True
        except Exception:
            logger.warning("INAC: click %s attempt %d failed", tab_selector, attempt)
    return False


async def _has_legacy_panel_ui(page: Any, first_tab_selector: str) -> bool:
    """检测旧版面板 UI 是否仍存在（INAC 2026 改版防护）。

    2026-08 实测 INAC expo.html / faena.html 已改版：旧版 jQuery UI 面板
    （#tabs-expo-* / #tabs-faena-*）已不存在，页面改为 queryform-panel 结构，
    且 DIAEUtils 的 cmdaction 命名也变了（如 exportacion-resumen 取代 expo_1）。
    在开始逐面板点击前先探测首个 tab selector，不存在则直接跳过整组面板，
    避免 13 个失效 selector × 每次 60s 超时累加把 fetch-all 的 600s 预算耗尽。
    """
    try:
        return await page.locator(first_tab_selector).count() > 0
    except Exception:
        return False


async def fetch_uruguay(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 INAC 爬取乌拉圭牛数据并写入源 DB。

    执行顺序：
    1. 周度 xlsx 直链抓取（无需 Playwright，始终执行，是最可靠的数据通道）
    2. 面板抓取（需要 Playwright，best-effort；INAC 改版后自动跳过）

    Args:
        source_db_path: 源 DB 路径（cattle_uruguay.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    # 检查 Playwright 可用性（不可用时跳过面板抓取，但仍可抓取周度直链）
    try:
        from playwright.async_api import async_playwright  # noqa: F401

        playwright_available = True
    except ImportError:
        playwright_available = False
        logger.warning(
            "INAC fetch: Playwright not installed. Panel scrape will be skipped, "
            "but weekly xlsx direct links still work. "
            "Install with: pip install playwright && playwright install chromium"
        )

    conn = sqlite3.connect(source_db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA foreign_keys=ON")

    # 确保元数据表
    # 统一为 7 列形态（含 last_data_date），与 grain_futures/argentina_ipcva 等
    # adapter 的 fetch_state 对齐——否则同库先被 7 列 DDL 建表后，6 值 INSERT 会报
    # "table fetch_state has 7 columns but 6 values were supplied"（#2 修复）。
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT, last_data_date TEXT DEFAULT '',
            PRIMARY KEY (source, dataset, slice_key)
        )
    """)
    # 幂等迁移：旧库 fetch_state 可能为 6 列（缺 last_data_date），补列对齐 7 列形态。
    try:
        cols = [r[1] for r in conn.execute("PRAGMA table_info(fetch_state)").fetchall()]
        if "last_data_date" not in cols:
            conn.execute("ALTER TABLE fetch_state ADD COLUMN last_data_date TEXT DEFAULT ''")
            conn.commit()
            logger.info("INAC: migrated fetch_state to add last_data_date column")
    except sqlite3.OperationalError:
        pass

    total_inserted = 0
    total_skipped = 0
    total_errors = 0

    # ── 周度 xlsx 直链抓取（无需 Playwright）先行 ──
    # INAC 2026 改版后旧版面板 selector 已失效（#tabs-expo-* / #tabs-faena-* 已不存在），
    # Playwright 面板路径实际不可用，且 13 个面板逐个超时会耗尽 fetch-all 的 600s 预算，
    # 导致整体 "External fetch timed out after 600 seconds"，连可用的周度直链也无法执行。
    # 周度直链（evolucion-semanal-de-faena.xlsx / serie-semanal-de-dressing.xlsx）是
    # 当前唯一稳定可用的数据通道，必须先执行，保证周度表始终能更新。
    try:
        weekly_count = await _fetch_weekly_xlsx(conn)
        total_inserted += weekly_count
        logger.info("INAC weekly: total %d rows inserted", weekly_count)
    except Exception as exc:
        logger.error("INAC weekly fetch: %s", exc)
        total_errors += 1

    # ── Playwright 面板抓取（best-effort；带改版检测 + 连续失败快速放弃）──
    if playwright_available:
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
                await page.goto(URL_EXPO, wait_until="networkidle", timeout=60000)
                if await _has_legacy_panel_ui(page, "#tabs-expo-1"):
                    logger.info("INAC: loaded EXPO page (legacy panel UI detected)")
                    _consecutive_skip = 0
                    for panel_id in range(1, 7):
                        panel_key = f"EXPO_P{panel_id}"
                        table_name = PANEL_TABLE_MAP.get(panel_key, f"expo_p{panel_id}")

                        # 已取消 completed=1 跳过逻辑（ADR：数据应始终可重新抓取）。
                        # INSERT OR IGNORE + row_hash 主键保证幂等，重复抓取不产生重复行，
                        # 因此不再需要 completed 作为“永久不再抓取”的阻塞开关。
                        # full_refresh 参数保留以备将来按需强制全量，但不作为跳过条件。

                        logger.info("INAC: scraping %s", panel_key)
                        try:
                            # 点击面板标签（带重试；失败计 skipped，不抛错）
                            tab_selector = f"#tabs-expo-{panel_id}" if panel_id > 1 else "#tabs-expo-1"
                            if not await _click_panel(page, tab_selector):
                                logger.warning("INAC %s: panel click failed, marking skipped", panel_key)
                                total_skipped += 1
                                _consecutive_skip += 1
                                # 连续失败说明面板组整体不可用，提前放弃整组，避免耗尽超时预算
                                if _consecutive_skip >= 2:
                                    logger.warning(
                                        "INAC: %d consecutive EXPO panel failures, aborting EXPO group",
                                        _consecutive_skip,
                                    )
                                    break
                                continue
                            _consecutive_skip = 0
                            await page.wait_for_timeout(2000)

                            # 下载 XLSX 数据
                            cookies = {c["name"]: c["value"] for c in await context.cookies()}
                            cmdaction = f"expo_{panel_id}"
                            data = await _download_xlsx(cookies, cmdaction)

                            if data:
                                rows = _parse_xlsx(data, table_name)
                                _ensure_table_dynamic(conn, table_name, rows[0] if rows else {"dummy": 0})
                                count = _insert_rows(conn, table_name, rows)
                                # completed 固定写为 0：仅作“上次成功抓取”的观测标记，
                                # 不再作为跳过后续抓取的条件。
                                conn.execute(
                                    "INSERT OR REPLACE INTO fetch_state "
                                    "(source, dataset, slice_key, completed, row_count, updated_at, last_data_date) "
                                    "VALUES (?, ?, ?, 0, ?, datetime('now'), NULL)",
                                    (SOURCE, panel_key, "latest", count),
                                )
                                conn.commit()
                                total_inserted += count
                                logger.info("INAC %s: done, %d rows", panel_key, count)

                        except Exception as exc:
                            logger.error("INAC %s: %s", panel_key, exc)
                            total_errors += 1
                else:
                    logger.warning(
                        "INAC: legacy EXPO tab UI (#tabs-expo-1) not found — site redesigned, "
                        "skipping EXPO panel scrape"
                    )
                    total_skipped += 6

                # ── 爬取 FAENA 面板 (P1~P7) ──
                await page.goto(URL_FAENA, wait_until="networkidle", timeout=60000)
                if await _has_legacy_panel_ui(page, "#tabs-faena-1"):
                    logger.info("INAC: loaded FAENA page (legacy panel UI detected)")
                    _consecutive_skip = 0
                    for panel_id in range(1, 8):
                        panel_key = f"FAENA_P{panel_id}"
                        table_name = PANEL_TABLE_MAP.get(panel_key, f"faena_p{panel_id}")

                        # 已取消 completed=1 跳过逻辑（同 EXPO 面板，见上文说明）。
                        # 数据应始终可重新抓取；幂等由 row_hash 主键保证。

                        logger.info("INAC: scraping %s", panel_key)
                        try:
                            # 点击面板标签（带重试；失败计 skipped，不抛错）
                            tab_selector = f"#tabs-faena-{panel_id}" if panel_id > 1 else "#tabs-faena-1"
                            if not await _click_panel(page, tab_selector):
                                logger.warning("INAC %s: panel click failed, marking skipped", panel_key)
                                total_skipped += 1
                                _consecutive_skip += 1
                                if _consecutive_skip >= 2:
                                    logger.warning(
                                        "INAC: %d consecutive FAENA panel failures, aborting FAENA group",
                                        _consecutive_skip,
                                    )
                                    break
                                continue
                            _consecutive_skip = 0
                            await page.wait_for_timeout(2000)

                            cookies = {c["name"]: c["value"] for c in await context.cookies()}
                            cmdaction = f"faena_{panel_id}"
                            data = await _download_xlsx(cookies, cmdaction)

                            if data:
                                rows = _parse_xlsx(data, table_name)
                                _ensure_table_dynamic(conn, table_name, rows[0] if rows else {"dummy": 0})
                                count = _insert_rows(conn, table_name, rows)
                                # completed 固定写为 0：仅作观测标记，不再作为跳过条件。
                                conn.execute(
                                    "INSERT OR REPLACE INTO fetch_state "
                                    "(source, dataset, slice_key, completed, row_count, updated_at, last_data_date) "
                                    "VALUES (?, ?, ?, 0, ?, datetime('now'), NULL)",
                                    (SOURCE, panel_key, "latest", count),
                                )
                                conn.commit()
                                total_inserted += count
                                logger.info("INAC %s: done, %d rows", panel_key, count)

                        except Exception as exc:
                            logger.error("INAC %s: %s", panel_key, exc)
                            total_errors += 1
                else:
                    logger.warning(
                        "INAC: legacy FAENA tab UI (#tabs-faena-1) not found — site redesigned, "
                        "skipping FAENA panel scrape"
                    )
                    total_skipped += 7

                await browser.close()

        except Exception as exc:
            logger.error("INAC panel scrape: %s", exc)
            total_errors += 1

    # 收尾：记录元数据并关闭连接（正常路径）。
    # 注：不再用 try/finally 包裹整段——周度与面板各有独立 try/except，
    # 若被外层 asyncio.wait_for 取消（CancelledError），跳过元数据记录反而更合理
    # （不把未完成的抓取记成“成功”）；sqlite 连接会随 GC 释放。
    try:
        _last = get_last_date(conn, "inac_monthly_slaughter_serie_faena", "year")
        record_fetch_meta(conn, "uruguay", last_date=str(_last) if _last else None, row_count=total_inserted)
    except Exception as _e:
        logger.warning(
            "Swallowed exception (non-fatal, observability added): %s",
            _e, exc_info=True,
        )
    conn.close()

    logger.info("INAC fetch complete: inserted=%d, skipped=%d, errors=%d", total_inserted, total_skipped, total_errors)
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 下载 & 解析
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def _download_xlsx(cookies: dict, cmdaction: str) -> bytes | None:
    """使用浏览器 cookies 下载 INAC XLSX 数据。"""
    import aiohttp

    async with aiohttp.ClientSession(headers={"User-Agent": UA}) as session:
        url = f"{API_URL}?cmdaction={cmdaction}&format=xlsx"
        try:
            async with session.get(url, cookies=cookies, timeout=aiohttp.ClientTimeout(total=60)) as resp:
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


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# INAC 周度 xlsx 抓取（覆盖 4 张周度表）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# (xlsx_url, sheet_name, table_name) → 一张表一份配置
_WEEKLY_XLSX_TABLES: list[tuple[str, str, str]] = [
    (WEEKLY_FAENA_XLSX, "Bovinos", "inac_weekly_slaughter_bovinos"),
    (WEEKLY_FAENA_XLSX, "Ovinos", "inac_weekly_slaughter_ovinos"),
    (WEEKLY_DRESSING_XLSX, "DCP3 BDD", "inac_weekly_dressing_dcp3_bdd"),
    (WEEKLY_DRESSING_XLSX, "Grafico", "inac_weekly_dressing_grafico"),
]

# 各 table 的数据起始行（1-indexed，跳过元数据/标题行）
_WEEKLY_DATA_START: dict[str, int] = {
    "inac_weekly_slaughter_bovinos": 9,   # Row 1-2 空, Row 3-7 元数据, Row 8 列标题
    "inac_weekly_slaughter_ovinos": 9,
    "inac_weekly_dressing_dcp3_bdd": 8,   # Row 1-6 元数据, Row 7 列标题
    "inac_weekly_dressing_grafico": 9,    # Row 1-7 元数据/筛选条件, Row 8 列标题
}


def _parse_weekly_xlsx(data_bytes: bytes, sheet_name: str, table_name: str) -> list[dict[str, Any]]:
    """解析 INAC 周度 xlsx 的单 sheet 为数据行列表。

    使用 COLUMN_MAPPINGS 做列名映射；按 _WEEKLY_DATA_START 跳过元数据行；
    所有行通过 _insert_rows 做 row_hash 幂等写入。
    """
    import openpyxl

    wb = openpyxl.load_workbook(io.BytesIO(data_bytes), data_only=True)
    if sheet_name not in wb.sheetnames:
        logger.warning("INAC weekly xlsx: sheet '%s' not found", sheet_name)
        return []

    ws = wb[sheet_name]
    col_map = COLUMN_MAPPINGS.get(table_name, [])
    start_row = _WEEKLY_DATA_START.get(table_name, 1)
    rows: list[dict[str, Any]] = []

    for row in ws.iter_rows(min_row=start_row, values_only=True):
        r: dict[str, Any] = {}
        for j, val in enumerate(row):
            if val is None:
                continue
            # 列名映射（col_map 为 None 或长度不足时跳过）
            if not col_map or j >= len(col_map):
                continue
            key = col_map[j]
            if isinstance(val, datetime):
                r[key] = val.strftime("%Y-%m-%d %H:%M:%S")
            elif isinstance(val, (int, float)):
                r[key] = float(val)
            else:
                v = str(val).strip()
                if v and v not in ("-", "", "."):
                    try:
                        r[key] = float(v.replace(".", "").replace(",", "."))
                    except (ValueError, AttributeError):
                        r[key] = v

        if r:
            rows.append(r)

    return rows


def _insert_rows_raw(conn: sqlite3.Connection, table: str, rows: list[dict[str, Any]]) -> int:
    """批量 INSERT（不移除 row_hash 去重），用于全量覆盖场景。"""
    count = 0
    for row in rows:
        cols = list(row.keys())
        quoted = ", ".join(f'"{c}"' for c in cols)
        placeholders = ", ".join("?" for _ in cols)
        values = tuple(row.get(c) for c in cols)
        try:
            conn.execute(
                f'INSERT INTO "{table}" ({quoted}) VALUES ({placeholders})',
                values,
            )
            count += 1
        except Exception:
            logger.exception("_insert_rows_raw error on table %s", table)
    conn.commit()
    return count


async def _fetch_weekly_xlsx(conn: sqlite3.Connection) -> int:
    """使用 aiohttp 下载 INAC 周度 xlsx 并写入 DB（幂等）。"""
    import aiohttp

    total = 0

    async with aiohttp.ClientSession(headers={"User-Agent": UA}) as session:
        # 按 xlsx_url 去重下载（同一个文件不同 sheet 共享一次下载）
        downloaded: dict[str, bytes] = {}

        for xlsx_url, sheet_name, table_name in _WEEKLY_XLSX_TABLES:
            try:
                if xlsx_url not in downloaded:
                    async with session.get(
                        xlsx_url, timeout=aiohttp.ClientTimeout(total=120)
                    ) as resp:
                        if resp.status != 200:
                            logger.warning("INAC weekly %s: HTTP %d", table_name, resp.status)
                            continue
                        downloaded[xlsx_url] = await resp.read()
                        logger.info(
                            "INAC weekly: downloaded %s (%d bytes)",
                            xlsx_url.rsplit("/", 1)[-1],
                            len(downloaded[xlsx_url]),
                        )

                data_bytes = downloaded[xlsx_url]
                rows = _parse_weekly_xlsx(data_bytes, sheet_name, table_name)
                if not rows:
                    logger.info("INAC weekly %s: 0 rows parsed", table_name)
                    continue

                # Grafico 表 schema 与 xlsx 不兼容（透视表，无固定列映射），跳过
                if table_name == "inac_weekly_dressing_grafico":
                    logger.info("INAC weekly %s: skipped (pivot table, incompatible schema)", table_name)
                    continue

                # 补齐元数据列
                for r in rows:
                    r["datasource"] = "INAC_Uruguay"
                    if "dataset" not in r and table_name not in ("inac_weekly_dressing_dcp3_bdd",):
                        r["dataset"] = "inac"

                # 全量覆盖策略：xlsx 是 INAC 完整历史快照（无增量接口），
                # 每次抓取先清空再全量 INSERT，避免 row_hash/PK 去重复杂性问题。
                conn.execute(f'DELETE FROM "{table_name}"')
                count = _insert_rows_raw(conn, table_name, rows)

                conn.execute(
                    "INSERT OR REPLACE INTO fetch_state "
                    "(source, dataset, slice_key, completed, row_count, updated_at, last_data_date) "
                    "VALUES (?, ?, ?, 0, ?, datetime('now'), NULL)",
                    (SOURCE, table_name, sheet_name.lower().replace(" ", "_"), count),
                )
                conn.commit()
                total += count
                logger.info("INAC weekly %s: %d rows (%d inserted)", table_name, len(rows), count)

            except Exception as exc:
                logger.error("INAC weekly %s: %s", table_name, exc)

    return total
