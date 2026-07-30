"""阿根廷 MAGyP (Ministerio de Agricultura, Ganadería y Pesca) Excel 数据下载适配器。

数据来源：MAGyP 畜牧业 Excel 报告。
下载方式：直接 HTTP 下载 .xlsx/.xls 文件 → 解析 → 写入源 DB。

共 4 个活跃数据源：
1. industry_indicators — 牛只月度指标仪表盘 (1990起，活跃)
2. cattle_slaughter  — 屠宰数据 (同源Excel子Sheet，活跃)
3. cattle_price      — 价格数据 (同源Excel子Sheet，活跃)
4. monthly_summary   — 月度摘要/IGMAG指数 (2016起，活跃)

迁移自 cattle_global/src/argentina/magyp/ (8 文件 ~2,300 行)。
"""

from __future__ import annotations

import hashlib
import logging
import os
import re
import sqlite3
import tempfile
from pathlib import Path
from typing import Any

import aiohttp
import pandas as pd

from backend.src.apps.crawler.infrastructure.db.connection_factory import connect

logger = logging.getLogger(__name__)

SOURCE = "argentina_magyp"

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 4 个 MAGyP Excel 数据源配置（URL 已更新至 MAGyP 最新路径）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

DATA_SOURCES = [
    {
        "key": "industry_indicators",
        "table": "industry_indicators",
        "url": "https://www.magyp.gob.ar/sitio/areas/ss_ganaderia/archivos/Planilla_indicadores_bovinos_desde_1990_MENSUAL.xlsx",
        "cn_name": "MAGyP 牛只月度指标仪表盘 (活跃, 1990-2026)",
    },
    {
        "key": "cattle_slaughter",
        "table": "cattle_slaughter",
        "url": "https://www.magyp.gob.ar/sitio/areas/ss_ganaderia/archivos/Planilla_indicadores_bovinos_desde_1990_MENSUAL.xlsx",
        "cn_name": "MAGyP 屠宰数据 (活跃, 同源Excel子Sheet)",
    },
    {
        "key": "cattle_price",
        "table": "cattle_price",
        "url": "https://www.magyp.gob.ar/sitio/areas/ss_ganaderia/archivos/Planilla_indicadores_bovinos_desde_1990_MENSUAL.xlsx",
        "cn_name": "MAGyP 价格数据 (活跃, 同源Excel子Sheet)",
    },
    {
        "key": "monthly_summary",
        "table": "monthly_summary",
        "url": "https://www.magyp.gob.ar/sitio/areas/ss_ganaderia/archivos/Planilla_indicadores_bovinos_desde_1990_MENSUAL.xlsx",
        "cn_name": "MAGyP 月度摘要/IGMAG指数 (活跃, 2016-2026)",
    },
    {
        "key": "mercosur_price",
        "table": "magyp_mercosur_price",
        "url": "",
        "skip_auto_fetch": True,
        "cn_name": (
            "MAGyP 南共市活牛价格对比。原始 Excel 已 404，现由 update_comparison_tables() "
            "增量续更：Argentina=MAGyP 主工作簿 Precio(Kg Vivo en Dólares) USD/kg；"
            "Brasil-SP=CEPEA boi gordo usd_arroba/15 (cattle_brazil.db)；"
            "Brasil-MT/MS/Uruguay/Paraguay 暂无可达源→留 NULL（与原冻结表一致）。"
        ),
    },
    {
        "key": "international_price",
        "table": "magyp_international_price",
        "url": "",
        "skip_auto_fetch": True,
        "cn_name": (
            "MAGyP 国际活牛价格对比。原始 Excel 已 404，现由 update_comparison_tables() "
            "增量续更：EE.UU=USDA LMR 2477 Live Steer/Heifer 加权均价 US$/cwt→US$/kg；"
            "Canadá=StatsCan 32100077 Alberta Steer/Heifer C$/cwt→US$/kg (FRED DEXCAUS 汇率)；"
            "Australia=MLA NLRS report/5 Heavy Steer(ind4)/Feeder Steer(ind3) c/kg→US$/kg (FRED DEXUSAL 汇率)。"
        ),
    },
    {
        "key": "mercosur_price_v2",
        "table": "magyp_mercosur_price_v2",
        "url": "https://www.magyp.gob.ar/sitio/areas/ss_ganaderia/archivos/Planilla_indicadores_bovinos_desde_1990_MENSUAL.xlsx",
        "cn_name": (
            "MAGyP 南共市活牛价格对比(重建V2, 替代源)。"
            "阿根廷=主工作簿 Precio(Kg Vivo en Dólares);"
            "巴西 SP=CEPEA boi gordo(usd_arroba/15, 取自 cattle_brazil.db cepea_precos);"
            "MT/MS/Uruguay/Paraguay 暂无可达源→留缺口。"
            "由 scripts/rebuild_arg_mercosur_v2.py 独立写入, 不接入 collector 调度。"
        ),
    },
    {
        # v2 临时工作表：用公开替代源重建 international_price（不接入自动 collector 调度）。
        # 主 fetch 循环会跳过本条目（skip_auto_fetch=True），避免把 JSON/CSV API 当 Excel 下载。
        "key": "international_price_v2",
        "table": "magyp_international_price_v2",
        "url": "https://mpr.datamart.ams.usda.gov/services/v1.1/reports",  # 主入口(USDA LMR)，真实 API
        "skip_auto_fetch": True,
        "cn_name": (
            "MAGyP 国际活牛价格对比(重建V2, 替代源)。"
            "美国=USDA LMR 5-Area Weekly Weighted Avg Direct Slaughter Cattle(Live, Steer/Heifer);"
            "加拿大=StatsCan 32-10-0077-01 Cattle for slaughter(Alberta 代理, C$/cwt 活重);"
            "澳大利亚=MLA NLRS National Heavy Steer / Feeder Steer 指标(c/kg lwt)。"
            "由 scripts/rebuild_arg_international_v2.py 独立写入, 不接入 collector 调度。"
        ),
        "api_endpoints": {
            "us": "https://mpr.datamart.ams.usda.gov/services/v1.1/reports/2477/History",
            "canada": "https://www150.statcan.gc.ca/n1/tbl/csv/32100077-eng.zip",
            "australia": "https://api-mlastatistics.mla.com.au/report/5",
        },
        "contract_columns": [
            "EE.UU / Novillo Choice",
            "EE.UU / Vaquillona Choice",
            "Canadá / Novillo",
            "Canadá / Vaquillona",
            "Australia / Novillo (1)",
            "Australia / Novillo (2)",
        ],
    },
]

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# magyp_mercosur_price_v2 合同列（前端契约名，逐字一致，含空格/重音/括号）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

MERCOSUR_V2_CONTRACT_COLUMNS = [
    "Argentina",
    "Brasil - SP (San Pablo)",
    "Brasil - MT (Rondonópolis)",
    "Brasil - MS (Três Lagoas)",
    "Uruguay",
    "Paraguay",
]

# 阿根廷列在原工作簿中的原始列名（用于源列名→契约名列映射）
_AR_GENTINA_RAW_COLS = (
    "Precio (Kg Vivo en Dólares)",
    "Precio (Kg Vivo en Dolares)",
    "Precio_Kg_Vivo_en_Dólares",
    "Precio_Kg_Vivo_en_Dolares",
)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# magyp_international_price_v2 合同列（前端契约名，逐字一致，含空格/重音/括号）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

INTERNATIONAL_V2_CONTRACT_COLUMNS = [
    "EE.UU / Novillo Choice",
    "EE.UU / Vaquillona Choice",
    "Canadá / Novillo",
    "Canadá / Vaquillona",
    "Australia / Novillo (1)",
    "Australia / Novillo (2)",
]

# 源 canonical 字段名 -> 契约列名 映射
# 独立脚本拉取三源后，先用这些 canonical 键组装行，再经 _remap_comparison_columns
# 重命名为契约名，从而保证列名逐字等于前端契约（不被 _clean_col_name 破坏）。
INTERNATIONAL_V2_FIELD_MAP = {
    "us_steer_live": "EE.UU / Novillo Choice",
    "us_heifer_live": "EE.UU / Vaquillona Choice",
    "ca_steer_slaughter": "Canadá / Novillo",
    "ca_heifer_slaughter": "Canadá / Vaquillona",
    "au_heavy_steer": "Australia / Novillo (1)",
    "au_feeder_steer": "Australia / Novillo (2)",
}


def _ensure_comparison_table(conn, table_name: str) -> None:
    """为对比价表建立保留契约列名的表。

    不使用 _ensure_table_dynamic，因为它会用 _clean_col_name 改写列名、破坏前端契约。
    这里显式用契约列名建表，价格列用 REAL（USD/kg，数值便于 diff/合并）。
    """
    if conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table_name,)).fetchone():
        return
    cols = ['"id" INTEGER PRIMARY KEY AUTOINCREMENT', '"row_hash" TEXT UNIQUE']
    cols += ['"period" TEXT', '"year" INTEGER', '"month" INTEGER', '"crawled_at" TEXT', '"Mes y año" TEXT']
    for c in INTERNATIONAL_V2_CONTRACT_COLUMNS:
        cols.append(f'"{c}" REAL')
    conn.execute(f'CREATE TABLE IF NOT EXISTS "{table_name}" ({", ".join(cols)})')


# HTTP 配置
HTTP_TIMEOUT = 60
HTTP_RETRIES = 3
HTTP_DELAY = 2

# 时间列关键词（用于自动识别）
YEAR_KEYS = {"año", "anio", "ano", "year"}
MONTH_KEYS = {"mes", "month"}
DATE_KEYS = {"fecha", "date", "periodo"}


async def fetch_argentina_magyp(source_db_path: str, full_refresh: bool = False) -> dict:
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

    conn = connect(source_db_path)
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
        conn.execute("BEGIN")
        async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
            for src in DATA_SOURCES:
                key = src["key"]
                table_name = src["table"]

                # v2 对比表由独立脚本 scripts/rebuild_arg_mercosur_v2.py 重建，
                # 不走正式 collector 调度，避免误触发其他表/生产流程。
                if key.endswith("_v2"):
                    logger.info(
                        "MAGyP %s: rebuilt out-of-band by scripts/rebuild_arg_mercosur_v2.py, skip in collector",
                        key,
                    )
                    continue

                # 检查增量（full_refresh 时跳过）
                if not full_refresh:
                    cur = conn.execute(
                        "SELECT completed FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
                        (SOURCE, key, "latest"),
                    )
                    row = cur.fetchone()
                    if row and row[0]:
                        logger.debug("MAGyP %s: already fetched, skip", key)
                        continue

                url = src["url"]
                # 跳过标记为 skip_auto_fetch 的数据源（由 update_comparison_tables 单独处理）
                if src.get("skip_auto_fetch"):
                    logger.debug("MAGyP %s: skip_auto_fetch=True, handled elsewhere", key)
                    continue
                # 跳过已停更的数据源（空 URL）
                if not url:
                    logger.info("MAGyP %s: source data discontinued, skip download (%s)", key, src["cn_name"])
                    continue

                logger.info("MAGyP: downloading %s (%s)", key, src["cn_name"])

                try:
                    # 下载 Excel
                    for attempt in range(HTTP_RETRIES):
                        try:
                            async with session.get(url) as resp:
                                if resp.status == 404:
                                    logger.warning(
                                        "MAGyP %s: HTTP 404, URL may have changed: %s",
                                        key,
                                        url,
                                    )
                                    raise RuntimeError(f"HTTP 404 for {url}")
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
                        continue

                    # 确保表存在
                    _ensure_table_dynamic(conn, table_name, rows[0])

                    # 写入数据
                    success, errors = _insert_rows(conn, table_name, rows)
                    conn.execute(
                        "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,?,datetime('now'))",
                        (SOURCE, key, "latest", success),
                    )
                    total_inserted += success
                    total_errors += errors
                    logger.info("MAGyP %s: done, %d rows (inserted=%d, errors=%d)", key, len(rows), success, errors)

                except Exception as exc:
                    logger.warning("MAGyP %s: %s", key, exc)
                    total_errors += 1

        conn.commit()

    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    logger.info("MAGyP fetch complete: inserted=%d, errors=%d", total_inserted, total_errors)
    return {"inserted": total_inserted, "skipped": 0, "errors": total_errors}


async def update_comparison_tables(source_db_path: str) -> dict:
    """增量续更 magyp_mercosur_price 和 magyp_international_price 表。

    原始 MAGyP 跨国对比 Excel 文件已 404，本函数用替代源
    （Argentina 主工作簿 / CEPEA / USDA LMR / StatsCan / MLA）
    在后台线程中增量拉取新月份数据，保证两表不再冻结。

    由 ArgentinaCollector._fetch_external() 调用，不影响主 MAGyP fetch 流程。

    Args:
        source_db_path: 源 DB 路径（cattle_argentina.db）

    Returns:
        {"mercosur_new": int, "intl_new": int, ...} 或 {"error": str}
    """
    import asyncio
    import sys as _sys

    # 路径解析加固（Cody 审查 #1）：优先环境变量，回退到 __file__ 推导，
    # 避免打包/容器化/目录重构后 parents[7] 指向错误目录
    _project_root = Path(os.environ.get("PROJECT_ROOT") or str(Path(__file__).resolve().parents[7]))
    _scripts_dir = os.environ.get("SCRIPTS_DIR") or str(_project_root / "scripts")
    if _scripts_dir not in _sys.path:
        _sys.path.insert(0, _scripts_dir)

    try:
        from update_arg_comparison import run_update
    except ImportError as e:
        logger.warning("update_comparison_tables: 无法导入 run_update: %s", e)
        return {"error": str(e), "mercosur_new": 0, "intl_new": 0}

    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(None, run_update, source_db_path, True, True)
    logger.info("update_comparison_tables result: %s", result)
    return result


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Excel 解析
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _parse_excel(path: str, source_key: str) -> list[dict[str, Any]]:
    """解析 MAGyP Excel 文件，处理多级表头和合并单元格。

    增强版 _detect_header_row：对合并单元格和空行有更好的容错。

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

    # 检测表头行（增强版，容错合并单元格 + 空行）
    header_row = _detect_header_row(raw)
    if header_row is None:
        logger.warning(
            "MAGyP %s: could not detect header row, first 5 rows:\n%s",
            source_key,
            raw.head(5).to_string(),
        )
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
            # 添加时间列翻译
            for tc in time_cols:
                if tc in data.columns:
                    r[f"_{tc}_zh"] = _translate_time_value(str(row_data[tc]))
            rows.append(r)

    return rows


def _detect_header_row(raw: pd.DataFrame, max_scan: int = 15) -> int | None:
    """自动检测表头行（增强版：合并单元格 + 空行容错）。

    改进：
    - max_scan 从 12 增加到 15，容纳更多表头行
    - 对合并单元格产生的 NaN 做前向填充检测
    - 空行跳过，不计入评分
    - 解析失败时输出 WARNING + 原始数据前 5 行

    Args:
        raw: 原始 DataFrame（header=None）
        max_scan: 最大扫描行数

    Returns:
        检测到的表头行索引，或 None（无法检测）
    """
    best_row = 0
    best_score = -1
    rows_to_scan = min(max_scan, len(raw))

    for i in range(rows_to_scan):
        row = raw.iloc[i]

        # 跳过全空行
        if row.isna().all():
            continue

        non_null = row.notna().sum()
        str_cells = sum(1 for v in row if isinstance(v, str) and str(v).strip())

        # 基础评分：非空单元格 + 字符串单元格
        score = non_null * 2 + str_cells

        # 合并单元格容错：检查前一行是否有 NaN 可被前向填充
        if i > 0:
            prev_row = raw.iloc[i - 1]
            # 如果前一行有值而当前行对应列为 NaN，可能是合并单元格
            merged_cells = sum(
                1 for j in range(min(len(prev_row), len(row))) if pd.notna(prev_row.iloc[j]) and pd.isna(row.iloc[j])
            )
            score -= merged_cells * 0.5  # 轻微扣分（合并单元格通常不是表头）

        # 时间关键词加分
        joined = " ".join(str(v).lower() for v in row if isinstance(v, str)).strip()
        if any(k in joined for k in ("año", "anio", "year", "mes", "fecha", "periodo")):
            score += 10

        # 数字列加分（典型的数据表头行下方会有数字）
        if i + 1 < len(raw):
            next_row = raw.iloc[i + 1]
            numeric_in_next = sum(1 for v in next_row if isinstance(v, (int, float)))
            if numeric_in_next > 0:
                score += numeric_in_next

        if score > best_score:
            best_score = score
            best_row = i

    if best_score <= 2:
        return None

    return best_row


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
# magyp_mercosur_price_v2 专用解析分支（独立分支，不复用 _parse_excel 的列名清理）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _remap_comparison_columns(
    src_rows: list[dict[str, Any]],
    col_map: dict[str, str],
    time_col: str,
) -> list[dict[str, Any]]:
    """源列名 → 前端契约名列 映射 + 合成 period(YYYY-MM)/year/month/Mes y año。

    用于 magyp_mercosur_price_v2 对比表：把各替代源解析出的原始列名
    rename 成契约名（逐字一致，含空格/重音/括号），并把时间列合成
    `period`(YYYY-MM) 作为透视键。缺口列（col_map 中未命中或值为 None）
    不会被写入，由调用方在合并阶段统一置 NULL。

    Args:
        src_rows: 替代源解析出的原始行（含 time_col 与若干数值列）
        col_map: {原始列名: 契约名}
        time_col: 原始时间列名

    Returns:
        契约化行列表，每行含 period/year/month/Mes y año 与命中到的契约列
    """
    out: list[dict[str, Any]] = []
    for r in src_rows:
        nr: dict[str, Any] = {}
        for raw, contract in col_map.items():
            v = r.get(raw)
            if v is None or (isinstance(v, float) and pd.isna(v)):
                continue
            nr[contract] = float(v) if isinstance(v, (int, float)) else v
        t = r.get(time_col)
        if t is None:
            continue
        try:
            dt = pd.to_datetime(t)
        except Exception:
            continue
        if pd.isna(dt):
            continue
        nr["period"] = dt.strftime("%Y-%m")
        nr["year"] = int(dt.year)
        nr["month"] = int(dt.month)
        nr["Mes y año"] = dt.strftime("%Y-%m-01 00:00:00")
        out.append(nr)
    return out


def _extract_argentina_comparison(path: str) -> list[dict[str, Any]]:
    """从 MAGyP 主工作簿提取阿根廷活牛价（USD/kg 活重）对比行。

    独立解析分支：直接定位含 `Mes/Año` 与 `Precio (Kg Vivo en Dólares)` 的表头，
    避免 _parse_excel 的 _clean_col_name 破坏重音/空格契约名。

    Args:
        path: 下载的 MAGyP 工作簿路径

    Returns:
        契约化行列表（含 period/year/month/Mes y año/Argentina）
    """
    ext = Path(path).suffix.lower()
    engine = "xlrd" if ext == ".xls" else "openpyxl"

    raw = pd.read_excel(path, engine=engine, header=None)

    # 定位表头行（含 Mes 与 Dólares）
    header_row = None
    for i in range(min(15, len(raw))):
        row = raw.iloc[i]
        joined = " ".join(str(v) for v in row if isinstance(v, str))
        if "Mes" in joined and ("Dólares" in joined or "Dolares" in joined):
            header_row = i
            break
    if header_row is None:
        logger.warning("mercosur_v2: no Argentina price header detected in workbook")
        return []

    df = pd.read_excel(path, engine=engine, header=header_row)
    df.columns = [str(c) for c in df.columns]

    mes_col = next((c for c in df.columns if "mes" in c.lower() and ("año" in c.lower() or "ano" in c.lower())), None)
    if mes_col is None:
        for c in df.columns:
            if "año" in c.lower() or "ano" in c.lower() or "mes" in c.lower():
                mes_col = c
                break
    price_col = next((c for c in df.columns if "dólares" in c.lower() or "dolares" in c.lower()), None)

    if mes_col is None or price_col is None:
        logger.warning("mercosur_v2: missing Mes/price column (mes=%s, price=%s)", mes_col, price_col)
        return []

    src_rows = []
    for _, row in df.iterrows():
        dt = row[mes_col]
        val = row[price_col]
        if pd.isna(dt) or pd.isna(val):
            continue
        src_rows.append({mes_col: dt, price_col: val})

    rows = _remap_comparison_columns(src_rows, {price_col: "Argentina"}, mes_col)
    logger.info("mercosur_v2: extracted %d Argentina comparison rows", len(rows))
    return rows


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


def _insert_rows(conn: sqlite3.Connection, table: str, rows: list[dict]) -> tuple[int, int]:
    """批量插入行（含 row_hash 去重 + 字段校验）。

    注意：不在此函数内 commit，由外层事务统一管理。

    Args:
        conn: SQLite 连接
        table: 目标表名
        rows: 待写入的数据行列表

    Returns:
        (success_count, error_count) 元组
    """
    REQUIRED_FIELDS = {"year", "month"}  # 行业指标仪表盘至少需要年月
    # 数值字段的合理范围
    NUMERIC_RANGES: dict[str, tuple[float, float]] = {
        "year": (1990, 2100),
        "month": (1, 12),
    }

    success_count = 0
    error_count = 0

    for row in rows:
        # ── 字段校验 ──
        # 1. 跳过无数据的行
        if not row or all(v is None for v in row.values()):
            continue

        # 2. 检查必填字段
        row_keys = set(str(k).lower() for k in row.keys())
        if not REQUIRED_FIELDS.issubset(row_keys):
            logger.debug("MAGyP insert: row missing required fields, skipping")
            error_count += 1
            continue

        # 3. 数值范围校验
        valid = True
        for col, (lo, hi) in NUMERIC_RANGES.items():
            val = row.get(col)
            if val is not None and isinstance(val, (int, float)):
                if val < lo or val > hi:
                    logger.error(
                        "MAGyP insert: field '%s' value %s out of range [%s, %s]",
                        col,
                        val,
                        lo,
                        hi,
                    )
                    valid = False
        if not valid:
            error_count += 1
            continue

        # ── 计算 row_hash 并插入 ──
        try:
            stable = str(sorted(row.items()))
            rh = hashlib.md5(stable.encode("utf-8")).hexdigest()
            row["row_hash"] = rh

            cols = [c for c in row.keys() if c not in ("index", "level_0")]
            quoted = ", ".join(f'"{c}"' for c in cols)
            placeholders = ", ".join("?" for _ in cols)
            values = tuple(row.get(c) for c in cols)

            conn.execute(
                f'INSERT OR IGNORE INTO "{table}" ({quoted}) VALUES ({placeholders})',
                values,
            )
            success_count += 1
        except Exception as exc:
            logger.error("MAGyP insert error: %s", exc)
            error_count += 1

    return success_count, error_count
