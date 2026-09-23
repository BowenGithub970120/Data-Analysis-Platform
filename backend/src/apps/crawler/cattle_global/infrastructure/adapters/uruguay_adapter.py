"""乌拉圭 INAC (Instituto Nacional de Carnes) 数据爬取适配器。

数据来源：INAC Uruguay 出口/屠宰数据面板 + 周度 xlsx 直链 + Power BI 嵌入看板。
技术方式：全 aiohttp 纯 HTTP 通道，无需 Playwright：
  - 周度 xlsx 直链（evolucion-semanal-de-faena.xlsx / serie-semanal-de-dressing.xlsx）
  - 面板 xlsx 下载（DIAEUtils?cmdaction=<CMD>&format=xlsx，POST 查询 → GET 下载）
  - Power BI publish-to-web 免鉴权取数（inac_precios / inac_exportacion_destino）
数据面板：EXPO_P2/P3/P4/P5 + FAENA_P1~P7（xlsx 通道）
         + PRECIOS_PBI / EXPO_P1_PBI（Power BI 通道）。
时间范围：2011-2026。

注意：
- INAC 2026 改版后旧版面板 UI（#tabs-expo-* / #tabs-faena-*）已删除，Playwright
  面板点击路径失效（且走代理 17891 抖动）。新版 DIAEUtils 直接暴露 cmdaction +
  format=xlsx 下载端点，纯 HTTP 即可拿到与面板一致的 xlsx，稳定且快（12 表 <90s）。
- 周度 xlsx 直链是当前最稳定通道，始终优先执行。
- inac_exportacion_destino 与 inac_precios 的 xlsx 通道已随 2026 改版失效（国家维度
  报表消失 / precios 返空壳 xlsx），二者改由 Power BI 通道采集，详见 _fetch_powerbi
  段落的口径与一致性说明。xlsx 通道只保留仍可用的面板。

迁移自 cattle_global/src/scrape/scrape_inac.py (1,259 行)。
"""

from __future__ import annotations

import asyncio
import io
import json
import logging
import re as _re
import sqlite3
from datetime import datetime, timezone
from typing import Any

import aiohttp

from backend.src.shared.core.ssrf import guarded_session
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
)

logger = logging.getLogger(__name__)

SOURCE = "uruguay"

# SQL 标识符白名单（审计 #21 列名净化）：
# 拒绝引号/分号/反引号/空白/连字符等注入字符；允许 ASCII 与 unicode 单词字符。
_IDENTIFIER_RE = _re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _safe_identifier(name: Any, *, fallback: str = "col") -> str:
    """净化 SQL 标识符（列名/表名）：剔除注入字符 + 白名单校验，非法回退 fallback。

    与 base_collector._safe_identifier 等价实现（审计 #21）：
    动态建表/插入路径必须走白名单，禁止把上游表头/键名直接拼进 SQL。
    """
    cleaned = str(name).replace('"', "").replace(";", "").replace("'", "").replace("`", "")
    cleaned = cleaned.strip()
    if not cleaned:
        return fallback
    if cleaned[0].isalpha() or cleaned[0] == "_":
        if all(c.isalnum() or c == "_" for c in cleaned):
            return cleaned
    return fallback


def _safe_table_name(name: Any) -> str:
    """净化表名并做白名单校验，非法直接抛错（表名多来自固定映射，不应存在非法值）。"""
    cleaned = str(name).replace('"', "").replace(";", "").replace("'", "").replace("`", "")
    cleaned = cleaned.strip()
    if cleaned and (cleaned[0].isalpha() or cleaned[0] == "_") and all(c.isalnum() or c == "_" for c in cleaned):
        return cleaned
    raise ValueError(f"Invalid table name: {name!r}")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# INAC 配置
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

API_URL = "https://www.inac.uy/inac/DIAEUtils"
DEFAULT_YEARS = range(2011, 2027)
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

# INAC 周度 xlsx 文件（直链，INAC 持续更新文件内容）：
# - serie-semanal-de-dressing.xlsx: Dressing/出肉率/体重（从 2013-09-22 起）✓ 仍可用
# 来源：INAC → Información y mercados → Publicaciones → Series
WEEKLY_DRESSING_XLSX = "https://www.inac.uy/innovaportal/file/14989/1/serie-semanal-de-dressing.xlsx"

# 复核（2026-09-08）：evolucion-semanal-de-faena.xlsx（INAC file/11998）实测 HTTP 200
# （size≈288KB），仍在线可用；此前 2026-08-30 的 404 判定为瞬时/WAF 误判，非永久下线。
# 该文件提供 Bovinos/Ovinos 周度屠宰头数（2005-01-02 起）。
# 现状：Power BI「Informe de Faena」为主采源（_fetch_powerbi_weekly_slaughter），
# 本 xlsx 直连作为备用通道仍在线——勿移除常量、勿删除该直链配置。
# （注：WEEKLY_FAENA_XLSX 直链常量此前随死配置清理一并移除；如需恢复直连主采须重建该常量。）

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
    # 注意：当前 fetch_uruguay 仅爬 EXPO/FAENA 面板，历史透视表不再被重采，
    #       其数据来自历史快照。inac_annual_slaughter_tabla_din_mica_1 已被
    #       3 张年度明细表（_1991_al_2000 / _2001 / _2002_en_adelante）取代并删除
    #       （2026-09-08）；其余 mica 标签表保留映射供前端读取。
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

    执行顺序：
    1. 周度 xlsx 直链抓取（aiohttp 直连，始终执行，是最可靠的数据通道）
    2. 面板抓取（纯 HTTP：POST 查询 → GET format=xlsx，见 _fetch_panel_http）
    3. Power BI 面板抓取（inac_precios / inac_exportacion_destino /
       inac_exportacion_mercados，见 _fetch_powerbi）
    4. INE 官方 IPC 抓取（ine_ipc，见 _fetch_ine_ipc）——INAC 的 preciospbi
       实体停更于 2024-12，官方通胀序列改由 INE 直连补上

    Args:
        source_db_path: 源 DB 路径（cattle_uruguay.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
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

    # ── 周度 xlsx 直链抓取（aiohttp 直连）先行 ──
    # 周度直链（evolucion-semanal-de-faena.xlsx / serie-semanal-de-dressing.xlsx）是
    # 最稳定可用的数据通道，必须先执行，保证周度表始终能更新。
    try:
        weekly_count = await _fetch_weekly_xlsx(conn)
        total_inserted += weekly_count
        logger.info("INAC weekly: total %d rows inserted", weekly_count)
    except Exception as exc:
        logger.error("INAC weekly fetch: %s", exc)
        total_errors += 1

    # ── 面板抓取（纯 HTTP，替代 Playwright）──
    # INAC 2026 改版后旧版面板 selector（#tabs-expo-* / #tabs-faena-*）已删除，
    # Playwright 点击路径失效。改版后 DIAEUtils 暴露 cmdaction + format=xlsx 下载
    # 端点，纯 HTTP 即可拿到面板数据（见 _fetch_panel_http）。单表失败计 skipped/error，
    # 不中断整体；12 表整体耗时 <90s，远低于 fetch-all 的 600s 超时预算。
    try:
        panel_inserted, panel_skipped, panel_errors = await _fetch_panel_http(conn)
        total_inserted += panel_inserted
        total_skipped += panel_skipped
        total_errors += panel_errors
        logger.info(
            "INAC panel: %d rows inserted, %d skipped, %d errors",
            panel_inserted,
            panel_skipped,
            panel_errors,
        )
    except Exception as exc:
        logger.error("INAC panel http fetch: %s", exc)
        total_errors += 1

    # ── Power BI 面板抓取（inac_precios / inac_exportacion_destino）──
    # 这两张表的 DIAEUtils xlsx 通道在 INAC 2026 改版后失效，数据已迁 Power BI
    # publish-to-web 嵌入看板。新通道免鉴权纯 HTTP，口径已与历史数据核对一致
    # （出口金额年度比值 1.0000~1.0006；价格月度 <1% 占 87.5%）。见 _fetch_powerbi。
    try:
        pbi_inserted, pbi_skipped, pbi_errors = await _fetch_powerbi(conn)
        total_inserted += pbi_inserted
        total_skipped += pbi_skipped
        total_errors += pbi_errors
        logger.info(
            "INAC powerbi: %d rows inserted, %d skipped, %d errors",
            pbi_inserted,
            pbi_skipped,
            pbi_errors,
        )
    except Exception as exc:
        logger.error("INAC powerbi fetch: %s", exc)
        total_errors += 1

    # ── INE 官方 IPC（独立于 INAC 的数据源）──
    # INAC Power BI 的 preciospbi 实体停更于 2024-12（已实拉上游确认），而乌拉圭官方
    # 消费物价指数由 INE 持续发布。此处直连 INE 官方 xlsx 补齐 2025 起的通胀序列。
    # 注意：ine_ipc 为乌拉圭 CPI 唯一官方来源（INE，Base Oct 2022=100）。
    try:
        ine_inserted, ine_skipped, ine_errors = await _fetch_ine_ipc(conn)
        total_inserted += ine_inserted
        total_skipped += ine_skipped
        total_errors += ine_errors
        logger.info(
            "INE ipc: %d rows inserted, %d skipped, %d errors",
            ine_inserted,
            ine_skipped,
            ine_errors,
        )
        # 元数据写入放编排层（与 _fetch_powerbi 一致）——采集函数本身不依赖 fetch_state，
        # 便于单测直接对内存/临时库调用。
        conn.execute(
            "INSERT OR REPLACE INTO fetch_state "
            "(source, dataset, slice_key, completed, row_count, updated_at, last_data_date) "
            "VALUES (?, ?, ?, 0, ?, datetime('now'), NULL)",
            (SOURCE, "INE_IPC", "latest", ine_inserted),
        )
        conn.commit()
    except Exception as exc:
        logger.error("INE ipc fetch: %s", exc)
        total_errors += 1

    # ── 年度 faena por departamento（INAC file/1277，1991→今）──
    # 重接 fetcher：上游 xlsx 仍活跃，但此前代码层无抓取逻辑（3 张年度表长期未更新）。
    # 按 year 分段 upsert 到 _1991_al_2000 / _2001 / _2002_en_adelante。
    # inac_annual_slaughter_tabla_din_mica_1 透视表已被 3 张年度明细表取代并删除（2026-09-08）。
    # ⚠️ 真实抓取需在可联网环境运行一次验证（沙箱联网被拦）。
    try:
        annual_inserted, annual_skipped, annual_errors = await _fetch_annual_faena_xlsx(conn)
        total_inserted += annual_inserted
        total_skipped += annual_skipped
        total_errors += annual_errors
        logger.info(
            "INAC annual faena: %d rows inserted, %d skipped, %d errors",
            annual_inserted,
            annual_skipped,
            annual_errors,
        )
    except Exception as exc:
        logger.error("INAC annual faena fetch: %s", exc)
        total_errors += 1

    # 收尾：记录元数据并关闭连接（正常路径）。
    # 注：不再用 try/finally 包裹整段——周度与面板各有独立 try/except，
    # 若被外层 asyncio.wait_for 取消（CancelledError），跳过元数据记录反而更合理
    # （不把未完成的抓取记成“成功”）；sqlite 连接会随 GC 释放。
    try:
        _last = get_last_date(conn, "inac_faena_bovinos_mensual", "year")
        record_fetch_meta(conn, "uruguay", last_date=str(_last) if _last else None, row_count=total_inserted)
    except Exception as _e:
        logger.warning(
            "Swallowed exception (non-fatal, observability added): %s",
            _e,
            exc_info=True,
        )
    conn.close()

    logger.info("INAC fetch complete: inserted=%d, skipped=%d, errors=%d", total_inserted, total_skipped, total_errors)
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 解析
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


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
    safe_table = _safe_table_name(table_name)
    cursor = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (safe_table,),
    )
    if cursor.fetchone():
        return

    col_defs = []
    for key, val in sample.items():
        # 审计 #21：动态建表列名必须白名单净化，禁止把上游表头直接拼进 CREATE TABLE
        safe_key = _safe_identifier(key)
        # int → INTEGER（year/month/week 与既有 inac 表口径一致），float → REAL，
        # 其余 → TEXT。bool 是 int 子类，归入 int（INTEGER）即可，本模块样本不含 bool。
        if isinstance(val, (bool, int)):
            col_defs.append(f'"{safe_key}" INTEGER')
        elif isinstance(val, float):
            col_defs.append(f'"{safe_key}" REAL')
        else:
            col_defs.append(f'"{safe_key}" TEXT')

    col_defs.append('"row_hash" TEXT PRIMARY KEY')
    create_sql = f'CREATE TABLE IF NOT EXISTS "{safe_table}" ({", ".join(col_defs)})'
    conn.execute(create_sql)
    conn.commit()


def _insert_rows(conn: sqlite3.Connection, table: str, rows: list[dict], replace: bool = False) -> int:
    """幂等写入面板行；返回真实插入/替换行数（非尝试行数）。

    默认 INSERT OR IGNORE（重复 row_hash / UNIQUE 冲突 → 静默跳过，不计数）；
    当表以业务键（如 inac_exportacion_evolucion 的 UNIQUE(ano, mes)）为快照语义、
    且旧行需被新值覆盖时，传 replace=True → INSERT OR REPLACE（冲突行被替换，rowcount=1）。

    count 通过 cursor.rowcount 统计真实落库行数：
    - OR IGNORE 命中 UNIQUE/row_hash 重复或 NOT NULL 违规 → rowcount=0（不再虚增）；
    - 真正插入/替换 → rowcount=1。

    row_hash 列是动态建表（_ensure_table_dynamic / _ensure_panel_table）才有的；
    预建的业务表（如 inac_precios，UNIQUE(categoria, tipo_precio, year, month)）没有该列，
    此时跳过 row_hash 写入，否则整批插入会以 "no column named row_hash" 全灭。
    """
    import hashlib

    mode = "OR REPLACE" if replace else "OR IGNORE"
    safe_table = _safe_table_name(table)

    # 用 PRAGMA 探测列存在性（不要用 SELECT 列名 + except —— 那会被磁盘 I/O 错误等
    # 非 schema 故障误触发，进而导致破坏性的跳过行为）。
    try:
        existing_cols = {r[1] for r in conn.execute(f'PRAGMA table_info("{safe_table}")').fetchall()}
    except sqlite3.Error as exc:
        logger.warning("INAC %s: PRAGMA table_info 失败(%s)，按无 row_hash 处理", safe_table, exc)
        existing_cols = set()
    has_row_hash = "row_hash" in existing_cols

    count = 0
    for row in rows:
        if has_row_hash:
            stable = str(sorted(row.items()))
            row["row_hash"] = hashlib.md5(stable.encode("utf-8")).hexdigest()

        # 审计 #21：插入列名走白名单净化（与 _ensure_table_dynamic 一致）
        cols = [_safe_identifier(c) for c in row.keys()]
        quoted = ", ".join(f'"{c}"' for c in cols)
        placeholders = ", ".join("?" for _ in cols)
        values = tuple(row.get(c) for c in cols)

        try:
            cur = conn.execute(
                f'INSERT {mode} INTO "{safe_table}" ({quoted}) VALUES ({placeholders})',
                values,
            )
            if cur.rowcount and cur.rowcount > 0:
                count += 1
        except Exception:
            logger.exception("Unexpected error in uruguay_adapter")

    conn.commit()
    return count


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# INAC 周度 xlsx 抓取（覆盖 4 张周度表）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# (xlsx_url, sheet_name, table_name) → 一张表一份配置
#
# 2026-09-08 复核：WEEKLY_FAENA_XLSX（evolucion-semanal-de-faena.xlsx，file id 11998）
# 实测 HTTP 200 仍在线（此前 404 为瞬时/WAF 误判）；周度屠宰（bovinos/ovinos）主采源
# 维持 Power BI 通道（_fetch_powerbi_weekly_slaughter），xlsx 直连作为备用保留不删。
# 此处 _WEEKLY_XLSX_TABLES 仅登记仍经 xlsx 直连主采的 dressing 表。
_WEEKLY_XLSX_TABLES: list[tuple[str, str, str]] = [
    (WEEKLY_DRESSING_XLSX, "DCP3 BDD", "inac_weekly_dressing_dcp3_bdd"),
]

# 各 table 的数据起始行（1-indexed，跳过元数据/标题行）
_WEEKLY_DATA_START: dict[str, int] = {
    "inac_weekly_slaughter_bovinos": 9,  # Row 1-2 空, Row 3-7 元数据, Row 8 列标题
    "inac_weekly_slaughter_ovinos": 9,
    "inac_weekly_dressing_dcp3_bdd": 8,  # Row 1-6 元数据, Row 7 列标题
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
    """批量 INSERT（不移除 row_hash 去重），用于全量覆盖场景。

    注意：不自行 COMMIT、不吞异常——由调用方在同一事务内原子提交；
    任一行写入失败即抛出，调用方整体回滚，保证「清空后灌数失败」时不丢旧数据。
    """
    safe_table = _safe_table_name(table)
    count = 0
    for row in rows:
        # 审计 #21：插入列名走白名单净化
        cols = [_safe_identifier(c) for c in row.keys()]
        quoted = ", ".join(f'"{c}"' for c in cols)
        placeholders = ", ".join("?" for _ in cols)
        values = tuple(row.get(c) for c in cols)
        conn.execute(
            f'INSERT INTO "{safe_table}" ({quoted}) VALUES ({placeholders})',
            values,
        )
        count += 1
    return count


async def _fetch_weekly_xlsx(conn: sqlite3.Connection) -> int:
    """使用 aiohttp 下载 INAC 周度 xlsx 并写入 DB（幂等）。"""

    total = 0

    async with guarded_session(headers={"User-Agent": UA}) as session:
        # 按 xlsx_url 去重下载（同一个文件不同 sheet 共享一次下载）
        downloaded: dict[str, bytes] = {}

        for xlsx_url, sheet_name, table_name in _WEEKLY_XLSX_TABLES:
            try:
                if xlsx_url not in downloaded:
                    try:
                        # 直链偶发瞬时 4xx/WAF 误判，用重试 + UA 轮换兜底
                        downloaded[xlsx_url] = await _http_get_retry(session, xlsx_url, n_retry=2)
                    except RuntimeError as exc:
                        logger.warning("INAC weekly %s: download failed: %s", table_name, exc)
                        continue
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

                # 补齐元数据列
                for r in rows:
                    r["datasource"] = "INAC_Uruguay"
                    if "dataset" not in r and table_name not in ("inac_weekly_dressing_dcp3_bdd",):
                        r["dataset"] = "inac"

                # 增量 upsert（红线 2026-08-29：禁止先 DELETE 整表再抓取）。
                # xlsx 虽为 INAC 完整快照，但改用 _insert_rows 的
                # INSERT OR IGNORE（row_hash 主键幂等）写入：任一行解析/写入
                # 失败仅跳过该行，旧数据原样保留，绝不整表清空；重跑同内容
                # 行 → row_hash 命中主键 → 静默跳过（无重复膨胀，失败保存量）。
                try:
                    count = _insert_rows(conn, table_name, rows, replace=False)
                except Exception:
                    logger.exception("INAC weekly %s: upsert failed (old data kept)", table_name)
                    continue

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


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# INAC 新版纯 HTTP 面板通道（替代 Playwright，2026-08 改版后实测）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# INAC 2026 改版后旧版面板 UI（#tabs-expo-* / #tabs-faena-*）已删除，Playwright
# 点击路径失效（且走代理 17891 抖动）。改版后的 DIAEUtils 直接暴露
#   GET  https://www.inac.uy/inac/DIAEUtils?cmdaction=<CMD>&format=xlsx
# 下载端点，无需浏览器即可拿到与面板一致的 xlsx。
#
# 通道细节（2026-08 实跑验证）：
# - 部分 cmdaction 直接 GET 带参数即可（如 exportacion-resumen / faena-especie），
#   但多数 cmdaction 直接 GET 会返回 0B 或 26B 空体（"$('#reportplace').html('')"）。
# - 稳定做法：先 POST 查询（服务端记住查询参数并下发 ipsessiondefault 会话 cookie），
#   再 GET ?cmdaction=<CMD>&format=xlsx 下载，与前端 faena.js/expo.js 行为一致。
# - 会话 cookie 由 aiohttp ClientSession 默认 CookieJar 自动维护，无需手动处理。
# - 不设代理（代理 17891 对 inac.uy 抖动）；aiohttp 直连稳定。
# - 单表失败只计 skipped/error，不中断整组；12 表整体耗时 <90s，
#   远低于 fetch-all 的 600s 超时预算。

# 最新数据月份兜底（datosiniciales 失败时使用；正常会动态获取 maxAno/maxMes）
_DEFAULT_PANEL_YEAR = 2026
_DEFAULT_PANEL_MONTH = 7

# cmdaction 实际可用性（2026-08 实测，POST 查询 → GET format=xlsx）：
#   EXPO_P1 exportacion-resumen              → 仅返回 Producto（产品）维度；inac_exportacion_destino
#          为国家（目的地）维度，但 DIAEUtils 已无任何国家维度报表（exportacion-destino 及 8 个
#          变体均 0B 空体，数据已迁 Power BI）→ 标记 unavailable，跳过并告警
#   PRECIOS precios                          → 返回 119KB 空壳 xlsx（仅标题行无数据，categoria 0/-1），
#          价格数据已迁 Power BI → 标记 unavailable，跳过并告警
#   EXPO_P2 exportaciones-query4/exportacion-producto → inac_exportacion_producto ✓ 130KB
#   EXPO_P3 exportacion-exportador           → inac_exportacion_exportador     ✓ 122KB
#   EXPO_P4 exportacion-mercados             → inac_exportacion_mercados       ✗ 需先 getmercados
#         逐市场查询（复杂度高），无参返回 26B 空体 → 本版保持 skipped + 注释说明
#   EXPO_P5 exportacion-evolucion            → inac_exportacion_evolucion      ✓ 116KB（replace=True）
#   FAENA_P1 faena-especie (4× categoria)    → inac_faena_bovinos_mensual      ✓ 需 4 次分类查询后合并
#   FAENA_P2 faena-especie (fromyear/especie) → inac_faena_especie             ✓ 126KB
#         另含品类细分：faena-especie + categoria=Novillos/Vacas/Terneros/Toros
#         （源 xlsx 支持 categoria 参数 → 补写品类行，与旧数据对齐）
#   FAENA_P3 faena-establecimiento-categoria → inac_faena_establecimiento      ✓ 117KB
#   FAENA_P4 faena-establecimiento-mes       → inac_faena_establecimiento_mes  ✓ 128KB
#   FAENA_P5 peso-promedio-categoria         → inac_faena_peso_categoria       ✓ 145KB
#   FAENA_P6 peso-promedio-especie           → inac_faena_peso_especie         ✓ 146KB
#   FAENA_P7 faena-edad-novillos             → inac_faena_edad                 ⏸ 已停写
#         （前端 extractors-extended.ts:72 已弃用 inac_faena_edad、改读 inac_faena_bovinos_mensual；
#          爬虫停写该表以消除冗余，DB 历史行保留不 DROP；标记 unavailable 跳过）
# 注：inac_exportacion_destino（EXPO_P1）与 inac_precios（PRECIOS）已不在此列表中。
# 两者的 DIAEUtils xlsx 通道在 INAC 2026 改版后失效（国家维度报表消失 / precios 返空壳 xlsx），
# 数据已迁 Power BI 嵌入看板 → 改由 _fetch_powerbi() 通道采集，见下方 Power BI 段落。
# 此处只保留仍可经 xlsx 通道获取的面板。
_PANEL_HTTP_TABLES: list[dict[str, Any]] = [
    {
        "panel_key": "EXPO_P2",
        "table": "inac_exportacion_producto",
        "query_cmd": "exportaciones-query4",
        "query_params": {
            "fromyear": "{year}",
            "frommonth": "{month}",
            "n1": "",
            "n2": "",
            "n3": "",
            "n4": "",
        },
        "download_cmd": "exportacion-producto",
        "parser": "expo_p2",
    },
    {
        "panel_key": "EXPO_P3",
        "table": "inac_exportacion_exportador",
        "query_cmd": "exportacion-exportador",
        "query_params": {},
        "download_cmd": "exportacion-exportador",
        "parser": "expo_p3",
    },
    {
        "panel_key": "EXPO_P5",
        "table": "inac_exportacion_evolucion",
        "query_cmd": "exportacion-evolucion",
        "query_params": {},
        "download_cmd": "exportacion-evolucion",
        "parser": "expo_p5",
        # 该表 UNIQUE(ano, mes) 为快照语义（当前+上年 12 月），旧行需被新值覆盖；
        # 用 OR REPLACE 而非 OR IGNORE，否则旧行永远挡住新行（EXPO_P5 静默失败根因）。
        "replace": True,
    },
    {
        "panel_key": "EXPO_P4",
        "table": "inac_exportacion_mercados",
        "query_cmd": "exportacion-mercados",
        "query_params": {"fromyear": "{year}", "frommonth": "{month}"},
        "download_cmd": "exportacion-mercados",
        # 需先 getmercados 逐市场查询（返回 26B 空体），面板 xlsx 通道无法下载分市场行（仅 Total=0）。
        # 2026-09-04 起该表改由 Power BI 通道 _fetch_powerbi_expo_mercados 采集（YTD 累计口径），
        # 故本面板条目保持 unavailable 跳过，避免面板通道重复空采造成 skipped 噪音。
        "unavailable": True,
        "unavailable_reason": (
            "exportacion-mercados 面板 xlsx 通道不可用（getmercados 返回空）；表已改由 "
            "_fetch_powerbi_expo_mercados（Power BI 通道）采集，勿移除本面板跳过标记"
        ),
    },
    {
        "panel_key": "FAENA_P1",
        "table": "inac_faena_bovinos_mensual",
        "query_cmd": "faena-especie",
        "query_params": {"fromyear": "{year}", "especie": "Bovinos"},
        "download_cmd": "faena-especie",
        "parser": "faena_p2",
        "kind": "faena_p1",
        # FAENA_P1 = 月度分品类屠宰（Novillos/Vacas/Terneros/Toros 合并成一行/月）。
        # faena-especie 支持 categoria 参数，需 4 次查询后按 month 合并；
        # 表 UNIQUE(year, month) → replace=True（OR REPLACE）覆盖整年。
        "categories": ["Novillos", "Vacas", "Terneros", "Toros"],
        "replace": True,
    },
    {
        "panel_key": "FAENA_P2",
        "table": "inac_faena_especie",
        "query_cmd": "faena-especie",
        "query_params": {"fromyear": "{year}", "especie": "Bovinos"},
        "download_cmd": "faena-especie",
        "parser": "faena_p2",
        "entity": "Bovinos",
        # 品类细分：faena-especie 支持 categoria 参数（Novillos/Vacas/Terneros/Toros），
        # 源 xlsx 含品类行 → 补写，恢复旧数据（品类细分）与新增汇总行并存。
        "categories": ["Novillos", "Vacas", "Terneros", "Toros"],
    },
    {
        "panel_key": "FAENA_P3",
        "table": "inac_faena_establecimiento",
        "query_cmd": "faena-establecimiento-categoria",
        # ⚠️ 口径警告（2026-08-25 修复后补充）：
        # faena-establecimiento-categoria 在 frommonth=1..tomonth=N 时返回「累计 YTD」值
        # （源文件头部实测 'Faena de Bovinos entre 1/2026 y N/2026'，行值是 1..N 月累计），
        # 而 inac_faena_establecimiento 表语义/历史（2011..2026-05）是「月度」值
        # （== inac_faena_establecimiento_mes 逐场月合计）。
        # 2026-07 旧抓取曾把累计值写入月度表 → 与 2026-01..05（月度）口径混用、6 月缺失，
        # 导致前端 extractSlaughterByEstablishment 在 7 月出现 122.7 万头假尖峰。
        # 2026-08-25 已用 INAC 快照（tmp_inac/test_estcat_bov.xlsx，1-6 月累计）重建
        # 2026-06/07 月度行（逐场逐品类，30/30 与 faena-establecimiento-mes 校验一致）。
        # 下次抓取请改用单月区间（frommonth=N, tomonth=N）取月度值，或写入后按累计差分转月度；
        # 切勿再把累计值直接写入本表。
        "query_params": {
            "fromyear": "{year}",
            "frommonth": "1",
            "toyear": "{year}",
            "tomonth": "{month}",
            "especie": "Bovinos",
        },
        "download_cmd": "faena-establecimiento-categoria",
        "parser": "faena_p3",
    },
    {
        "panel_key": "FAENA_P4",
        "table": "inac_faena_establecimiento_mes",
        "query_cmd": "faena-establecimiento-mes",
        # 关键：不能传 categoria=Novillos！faena-establecimiento-mes 带 categoria 只返回该品类
        # （Novillos-only），而历史 inac_faena_establecimiento_mes 是全品类口径（月合计 ==
        # FAENA_P2 'Bovinos'）。不带 categoria 时返回「Bovinos 全品类」月屠宰分布，
        # 2026-08 实测月合计与 FAENA_P2 'Bovinos' 完全一致（6月=193620 / 7月=197336）。
        # 之前传 Novillos 导致前端看到 5月171,679 → 6月98,575 的假腰斩（2026-08-24 修复）。
        "query_params": {"fromyear": "{year}", "especie": "Bovinos"},
        "download_cmd": "faena-establecimiento-mes",
        "parser": "faena_p4",
    },
    {
        "panel_key": "FAENA_P5",
        "table": "inac_faena_peso_categoria",
        "query_cmd": "peso-promedio-categoria",
        "query_params": {"fromyear": "{year}", "categoria": "Novillos"},
        "download_cmd": "peso-promedio-categoria",
        "parser": "faena_peso",
        "entity": "Novillos",
        "entity_col": "categoria",
    },
    {
        "panel_key": "FAENA_P6",
        "table": "inac_faena_peso_especie",
        "query_cmd": "peso-promedio-especie",
        "query_params": {"fromyear": "{year}", "especie": "Bovinos"},
        "download_cmd": "peso-promedio-especie",
        "parser": "faena_peso",
        "entity": "Bovinos",
        "entity_col": "especie",
    },
    {
        # 审计：前端已弃用 inac_faena_edad（extractors-extended.ts:72 改读 bovinos_mensual），
        # 停写该表消除冗余（DB 历史行保留不 DROP）。标记 unavailable 让 _fetch_panel_http 跳过，
        # 不发起无谓的查询/下载，避免 skipped 噪音。_p_faena_p7 解析器保留以备未来复用。
        "panel_key": "FAENA_P7",
        "table": "inac_faena_edad",
        "query_cmd": "faena-edad-novillos",
        "query_params": {"fromyear": "{year}", "especie": "Bovinos", "categoria": "Novillos"},
        "download_cmd": "faena-edad-novillos",
        "parser": "faena_p7",
        "entity": "Novillos",
        "unavailable": True,
        "unavailable_reason": (
            "前端已弃用 inac_faena_edad（改读 inac_faena_bovinos_mensual），停写该表消除冗余；DB 历史行保留不 DROP"
        ),
    },
]

# 写库时补齐的元数据列（与旧面板数据一致）
_PANEL_META_EXPO = {"datasource": "INAC_Uruguay", "dataset": "inac_expo"}
_PANEL_META_FAENA = {"datasource": "INAC_Uruguay", "dataset": "inac_faena"}


def _s(row: tuple, i: int) -> str:
    """取单元格字符串（越界/None → ""）。"""
    if i < len(row) and row[i] is not None:
        return str(row[i]).strip()
    return ""


def _cell(row: tuple, i: int) -> Any:
    """取单元格原始值（越界 → None）。"""
    return row[i] if i < len(row) else None


def _num(v: Any) -> float | None:
    """解析 INAC 报表中的数字（西班牙语区格式：点=千分位、逗号=小数点）。

    处理矩阵（2026-08 实测 xlsx 单元格值）：
      仅逗号：'3,93%' → 3.93、'538,5' → 538.5、'54,69' → 54.69、'-11,65%' → -11.65
      逗号+点：'1.585,5' → 1585.5、'1.538,5' → 1538.5（点=千分位、逗号=小数点）
      仅点（无逗号）：'182.967' → 182967.0、'15.478' → 15478.0、'1.585.518' → 1585518.0、
                      '256.868' → 256868.0、'31.711' → 31711.0、'34.000' → 34000.0
      纯整数：'894' → 894.0、'0' → 0.0、'728' → 728.0
      空/占位：''、'-'、'.'、'…'、'-/.' → None
    """
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip()
    if s in ("", "-", ".", "…"):
        return None
    s = s.replace("%", "").replace(" ", "")
    if "," in s:
        # 逗号=小数点；若同时有点则点=千分位，先剥离再换逗号
        s = s.replace(".", "").replace(",", ".")
    else:
        # 无逗号：西语区小数必用逗号，故所有点都只能是千分位，直接剥离
        s = s.replace(".", "")
    try:
        return float(s)
    except ValueError:
        return None


def _month_num(name: str) -> int | None:
    """西班牙语月份名 → 1-12；识别失败返回 None。"""
    key = name.strip().lower()
    if not key:
        return None
    return MES_MAP.get(key)


def _year_month_from_filename(filename: str) -> tuple[int, int] | None:
    """从 INAC 源文件名提取 (year, month)。

    例如 'expo_destino_2026_06.xls' → (2026, 6)。
    审计 #29：inac_exportacion_destino 年份 -1 偏移的根因是解析年份依赖报表内
    列位推断而非源文件为锚；修正为优先从 source_file 提取正确年份。
    """
    if not filename:
        return None
    m = _re.search(r"(19|20)\d{2}[_\-]\d{1,2}", filename)
    if not m:
        return None
    ym = m.group(0).replace("_", "-").split("-")
    try:
        year, month = int(ym[0]), int(ym[1])
    except (ValueError, IndexError):
        return None
    if not (1 <= month <= 12):
        return None
    return year, month


def _content_disposition_filename(header: str) -> str:
    """从 HTTP Content-Disposition 响应头提取文件名（如 expo_destino_2026_06.xls）。"""
    if not header:
        return ""
    m = _re.search(r'filename\*?=(?:UTF-8\'\')?"?([^";]+)"?', header, _re.IGNORECASE)
    if not m:
        return ""
    return m.group(1).strip()


def _p_expo_p1(rows: list[tuple], meta: dict) -> list[dict[str, Any]]:
    """exportacion-resumen：Exportaciones acumuladas por producto（Enero/Julio 双年）。"""
    year, month = meta["year"], meta["month"]
    # 审计 #29：优先以源文件为锚提取年份（如 expo_destino_2026_06.xls → 2026/06），
    # 修正 inac_exportacion_destino 年份 -1 偏移（源文件 2026_06 与 year/mes 错位）。
    source_file = meta.get("source_file") or ""
    file_ym = _year_month_from_filename(source_file)
    if file_ym:
        year, month = file_ym
        logger.info("INAC EXPO_P1: anchored year/month from source_file %s -> %d/%d", source_file, year, month)
    out: list[dict[str, Any]] = []
    for r in rows:
        name = _s(r, 1)
        if not name or name == "Total":
            continue
        v_now = _num(_cell(r, 8))
        v_prev = _num(_cell(r, 11))
        if v_now is not None:
            out.append({**_PANEL_META_EXPO, "year": year, "month": month, "pais": name, "value": v_now})
        if v_prev is not None:
            out.append({**_PANEL_META_EXPO, "year": year - 1, "month": month, "pais": name, "value": v_prev})
    return out


def _p_expo_p2(rows: list[tuple], meta: dict) -> list[dict[str, Any]]:
    """exportacion-producto：Exportaciones por producto（层级 n1→n2→n3→n4 + Monto/Peso）。"""
    year, month = meta["year"], meta["month"]
    out: list[dict[str, Any]] = []
    # imported_at：新抓取补写（库内该列此前冻结为 legacy 初始导入值，见审计 #imported_at）
    now_iso = datetime.now().isoformat()
    cur = {"n1": "", "n2": "", "n3": "", "n4": ""}
    for r in rows:
        c1, c5, c6, c8 = _s(r, 1), _s(r, 5), _s(r, 6), _s(r, 8)
        m = _num(_cell(r, 17))
        peso = _num(_cell(r, 22))
        if c1 == "Producto" or c1 == "TOTAL GENERAL":
            continue
        if c1:
            cur = {"n1": c1, "n2": c5, "n3": c6, "n4": c8}
        elif c5:
            cur.update({"n2": c5, "n3": c6, "n4": c8})
        elif c6:
            cur.update({"n3": c6, "n4": c8})
        elif c8:
            cur["n4"] = c8
        if m is not None or peso is not None:
            out.append(
                {
                    **_PANEL_META_EXPO,
                    "year": year,
                    "month": month,
                    **cur,
                    "usd_mil": m,
                    "peso_ton": peso,
                    "imported_at": now_iso,
                }
            )
    return out


def _p_expo_p3(rows: list[tuple], meta: dict) -> list[dict[str, Any]]:
    """exportacion-exportador：Exportaciones por exportador（Mes / Enero-Julio 双年）。"""
    year, month = meta["year"], meta["month"]
    out: list[dict[str, Any]] = []
    # imported_at：新抓取补写（库内该列此前冻结为 legacy 初始导入值，见审计 #imported_at）
    now_iso = datetime.now().isoformat()
    for r in rows:
        name = _s(r, 1)
        if not name or name == "Total":
            continue
        v26m = _num(_cell(r, 7))
        v26a = _num(_cell(r, 12))
        v25m = _num(_cell(r, 20))
        v25a = _num(_cell(r, 23))
        if v26m is not None or v26a is not None:
            out.append(
                {
                    **_PANEL_META_EXPO,
                    "year": year,
                    "month": month,
                    "exporter": name,
                    "usd_mensual": v26m,
                    "usd_acumulado": (v26a if v26a not in (0, 0.0) else None),
                    "imported_at": now_iso,
                }
            )
        if v25m is not None or v25a is not None:
            out.append(
                {
                    **_PANEL_META_EXPO,
                    "year": year - 1,
                    "month": month,
                    "exporter": name,
                    "usd_mensual": v25m,
                    "usd_acumulado": (v25a if v25a not in (0, 0.0) else None),
                    "imported_at": now_iso,
                }
            )
    return out


def _p_expo_p5(rows: list[tuple], meta: dict) -> list[dict[str, Any]]:
    """exportacion-evolucion：Evolución mensual（2026/2025 双年按月）。

    注意：inac_exportacion_evolucion 表有 `scraped_at TEXT NOT NULL` 且
    `UNIQUE(ano, mes)`。旧实现不产出 scraped_at → INSERT OR IGNORE 静默丢弃全部行
    （NOT NULL 违规不抛异常），导致 EXPO_P5 报 24 行但表内 0 新增。
    这里补上 scraped_at，并在配置侧用 replace=True（OR REPLACE）覆盖旧行。
    """
    year = meta["year"]
    out: list[dict[str, Any]] = []
    keys = ("bovinos_usd_mil", "ovinos_usd_mil", "otros_usd_mil", "total_usd_mil")
    scraped_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for r in rows:
        mnum = _month_num(_s(r, 1))
        if not mnum:
            continue
        row26 = {
            **_PANEL_META_EXPO,
            "ano": year,
            "mes": mnum,
            "scraped_at": scraped_at,
            "bovinos_usd_mil": _num(_cell(r, 6)),
            "ovinos_usd_mil": _num(_cell(r, 9)),
            "otros_usd_mil": _num(_cell(r, 11)),
            "total_usd_mil": _num(_cell(r, 15)),
        }
        row25 = {
            **_PANEL_META_EXPO,
            "ano": year - 1,
            "mes": mnum,
            "scraped_at": scraped_at,
            "bovinos_usd_mil": _num(_cell(r, 22)),
            "ovinos_usd_mil": _num(_cell(r, 26)),
            "otros_usd_mil": _num(_cell(r, 30)),
            "total_usd_mil": _num(_cell(r, 35)),
        }
        if any(row26[k] is not None for k in keys):
            out.append(row26)
        if any(row25[k] is not None for k in keys):
            out.append(row25)
    return out


def _p_faena_p2(rows: list[tuple], meta: dict) -> list[dict[str, Any]]:
    """faena-especie：Faena por especie（按月，当年/上年 Cabezas）。"""
    year = meta["year"]
    especie = meta.get("entity") or "Bovinos"
    out: list[dict[str, Any]] = []
    for r in rows:
        mnum = _month_num(_s(r, 1))
        if not mnum:
            continue
        c_now = _num(_cell(r, 7))
        c_prev = _num(_cell(r, 12))
        if c_now is not None or c_prev is not None:
            out.append(
                {
                    **_PANEL_META_FAENA,
                    "year": year,
                    "month": mnum,
                    "categoria": especie,
                    "cabezas": c_now,
                    "cabezas_py": c_prev,
                }
            )
    return out


def _p_faena_p3(rows: list[tuple], meta: dict) -> list[dict[str, Any]]:
    """faena-establecimiento-categoria：Faena por establecimiento（期间累计，截至 month 月）。"""
    year, month = meta["year"], meta["month"]
    out: list[dict[str, Any]] = []
    for r in rows:
        name = _s(r, 1)
        if not name or name == "Total":
            continue
        out.append(
            {
                **_PANEL_META_FAENA,
                "year": year,
                "month": month,
                "establecimiento": name,
                "novillos": _num(_cell(r, 9)),
                "vacas": _num(_cell(r, 12)),
                "terneros": _num(_cell(r, 15)),
                "toros": _num(_cell(r, 19)),
                "total": _num(_cell(r, 24)),
            }
        )
    return out


# faena-establecimiento-mes：月列头（报表透视布局）→ 该月数值所在列索引（0-based）。
# 2026-08 实测 INAC 报表生成器布局，列位稳定。
# ⚠️ 审计 #26：仅在表头无法动态识别月份列时作为回退；正常路径按表头动态映射。
_FAENA_P4_VALUE_COLS: dict[int, int] = {
    1: 7,
    2: 10,
    3: 12,
    4: 14,
    5: 19,
    6: 22,
    7: 27,
    8: 31,
    9: 34,
    10: 37,
    11: 42,
    12: 46,
}


def _find_faena_p4_header(rows: list[tuple]) -> tuple[int, dict[int, int]]:
    """在报表前几行中定位包含西班牙语月份名的表头行。

    Returns:
        (header_idx, month→列索引映射)；找不到月份表头时返回 (-1, {})。
    """
    best_idx = -1
    best_map: dict[int, int] = {}
    for idx in range(min(5, len(rows))):
        col_map: dict[int, int] = {}
        for j in range(len(rows[idx])):
            mnum = _month_num(_s(rows[idx], j))
            if mnum:
                col_map[mnum] = j
        if len(col_map) > len(best_map):
            best_idx, best_map = idx, col_map
    return best_idx, best_map


def _p_faena_p4(rows: list[tuple], meta: dict) -> list[dict[str, Any]]:
    """faena-establecimiento-mes：Faena por establecimiento por mes（透视 → 长表）。

    审计 #26：不再硬编码列位。先扫描表头按月份名动态映射数值列（源表头存在才取），
    并做列位漂移检测：期望的 12 个月列缺失时记 error 日志而非静默错位；
    表头完全无法识别时回退到 _FAENA_P4_VALUE_COLS（兼容旧版/测试桩）。
    """
    year = meta["year"]
    out: list[dict[str, Any]] = []
    if not rows:
        return out

    header_idx, col_by_month = _find_faena_p4_header(rows)
    if col_by_month:
        # 表头动态映射命中：做列位漂移检测
        missing_months = [m for m in range(1, 13) if m not in col_by_month]
        if missing_months:
            logger.error(
                "INAC FAENA_P4 column drift: months %s not found in header row %d (header=%s)",
                missing_months,
                header_idx,
                rows[header_idx],
            )
        data_rows = rows[header_idx + 1 :]
    else:
        # 表头无法识别 → 回退硬编码映射，并记 error（宁可显式告警，不静默错位）
        logger.error(
            "INAC FAENA_P4: cannot detect month header in first 5 rows, "
            "falling back to hardcoded column map (potential layout drift)"
        )
        col_by_month = dict(_FAENA_P4_VALUE_COLS)
        data_rows = rows

    for r in data_rows:
        name = _s(r, 1)
        if not name or name == "Total":
            continue
        for mnum in range(1, 13):
            vcol = col_by_month.get(mnum)
            if vcol is None or vcol >= len(r):
                continue
            v = _num(_cell(r, vcol))
            if v is None:
                continue
            out.append(
                {
                    **_PANEL_META_FAENA,
                    "year": year,
                    "month": mnum,
                    "establecimiento": name,
                    "cabezas": v,
                }
            )
    return out


def _p_faena_peso(rows: list[tuple], meta: dict) -> list[dict[str, Any]]:
    """peso-promedio-*：Peso promedio（按月，当年/上年；entity_col=categoria|especie）。"""
    year = meta["year"]
    entity_col = meta.get("entity_col") or "categoria"
    entity = meta.get("entity") or ""
    out: list[dict[str, Any]] = []
    for r in rows:
        mnum = _month_num(_s(r, 1))
        if not mnum:
            continue
        out.append(
            {
                **_PANEL_META_FAENA,
                "year": year,
                "month": mnum,
                entity_col: entity,
                "kg_pie": _num(_cell(r, 5)),
                "kg_4ta": _num(_cell(r, 11)),
                "rendimiento": _num(_cell(r, 14)),
                "kg_pie_py": _num(_cell(r, 20)),
                "kg_4ta_py": _num(_cell(r, 26)),
                "rendimiento_py": _num(_cell(r, 29)),
            }
        )
    return out


def _p_faena_p7(rows: list[tuple], meta: dict) -> list[dict[str, Any]]:
    """faena-edad-novillos：Faena por edad（Novillo dl / 2 4d / 6d / 8d / Subtotal）。"""
    year = meta["year"]
    categoria = meta.get("entity") or "Novillos"
    out: list[dict[str, Any]] = []
    for r in rows:
        mnum = _month_num(_s(r, 10))
        if not mnum:
            continue
        out.append(
            {
                **_PANEL_META_FAENA,
                "year": year,
                "month": mnum,
                "categoria": categoria,
                "novillo_dl": _num(_cell(r, 13)),
                "novillo_2_4d": _num(_cell(r, 16)),
                "novillo_6d": _num(_cell(r, 20)),
                "novillo_8d": _num(_cell(r, 24)),
                "subtotal": _num(_cell(r, 27)),
            }
        )
    return out


_PANEL_PARSERS: dict[str, Any] = {
    "expo_p1": _p_expo_p1,
    "expo_p2": _p_expo_p2,
    "expo_p3": _p_expo_p3,
    "expo_p5": _p_expo_p5,
    "faena_p2": _p_faena_p2,
    "faena_p3": _p_faena_p3,
    "faena_p4": _p_faena_p4,
    "faena_peso": _p_faena_peso,
    "faena_p7": _p_faena_p7,
}


def _parse_panel_xlsx(data: bytes, parser: str, meta: dict) -> list[dict[str, Any]]:
    """解析新版面板 xlsx（报表/透视布局）为与现有表 schema 对齐的长表行。"""
    fn = _PANEL_PARSERS.get(parser)
    if fn is None:
        return []
    try:
        import openpyxl

        wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
    except Exception as exc:
        logger.warning("INAC: openpyxl failed for parser %s: %s", parser, exc)
        return []
    ws = wb[wb.sheetnames[0]]
    rows = list(ws.iter_rows(values_only=True))
    return fn(rows, meta)


def _is_future_period(year: Any, month: Any) -> bool:
    """True 若 (year, month) 严格晚于当前年月（占位未来月）。

    INAC 面板 xlsx 模板全年 12 行预填，未来月份当前年值全 NULL（仅 *_py 上年对比为真实值）。
    若不拦截，未来月占位行会被写入库，导致新鲜度扫描误报 future_date（CRIT）+ 图表未来平线。
    仅按日历判定（不依赖"值是否全 NULL"），因为 *_py 列是非 NULL 真实值，值判会漏掉它们。
    """
    try:
        y = int(float(year))
        m = int(float(month))
    except (TypeError, ValueError):
        return False
    now = datetime.now()
    return (y, m) > (now.year, now.month)


def _filter_future_periods(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """剔除未来月份占位行（year/month 严格大于当前年月）。

    适用于所有面板解析器产出（faena_*/expo_*）；周度 xlsx 走 end_date 不参与此过滤。
    """
    return [r for r in rows if not _is_future_period(r.get("year"), r.get("month"))]


def _ensure_panel_table(conn: sqlite3.Connection, table_name: str, sample: dict) -> None:
    """确保面板表存在且带 row_hash 列（_insert_rows 幂等依赖）。

    旧面板表由历史导入脚本创建（无 row_hash），直接 _insert_rows 会报
    "no column named row_hash"；这里为旧表补列 + 唯一索引，保证 INSERT OR IGNORE
    幂等去重，重复抓取不产生重复行。
    """
    cursor = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (table_name,),
    )
    if not cursor.fetchone():
        _ensure_table_dynamic(conn, table_name, sample)
        return
    safe_table = _safe_table_name(table_name)
    cols = [r[1] for r in conn.execute(f'PRAGMA table_info("{safe_table}")').fetchall()]
    if "row_hash" not in cols:
        conn.execute(f'ALTER TABLE "{safe_table}" ADD COLUMN row_hash TEXT')
        conn.execute(f'CREATE UNIQUE INDEX IF NOT EXISTS "idx_{safe_table}_row_hash" ON "{safe_table}" ("row_hash")')
        conn.commit()
        logger.info("INAC: added row_hash column to %s for idempotent panel writes", table_name)
    else:
        # 列已存在但旧表可能缺唯一索引（INSERT OR IGNORE 幂等依赖它）。
        # 数据干净时建立；历史脏数据存在重复 row_hash 时降级跳过而非中断采集。
        try:
            conn.execute(
                f'CREATE UNIQUE INDEX IF NOT EXISTS "idx_{safe_table}_row_hash" ON "{safe_table}" ("row_hash")'
            )
            conn.commit()
        except sqlite3.OperationalError:
            logger.warning(
                "INAC: %s 存在重复 row_hash，无法建立唯一索引（幂等降级，重复行不会去重）",
                table_name,
            )


async def _panel_datos_iniciales(session: Any) -> tuple[int, int]:
    """获取 INAC 最新数据月份（maxAno/maxMes），失败回退默认值。"""
    try:
        async with session.post(
            API_URL,
            data={"cmdaction": "datosiniciales", "app": "faena"},
            timeout=aiohttp.ClientTimeout(total=30),
        ) as resp:
            text = await resp.text()
        import json

        data = json.loads(text)
        year = int(data.get("maxAno") or _DEFAULT_PANEL_YEAR)
        month = int(data.get("maxMes") or _DEFAULT_PANEL_MONTH)
        logger.info("INAC: datosiniciales -> maxAno=%d maxMes=%d", year, month)
        return year, month
    except Exception as exc:
        logger.warning(
            "INAC: datosiniciales failed (%s), using defaults %d/%d",
            exc,
            _DEFAULT_PANEL_YEAR,
            _DEFAULT_PANEL_MONTH,
        )
        return _DEFAULT_PANEL_YEAR, _DEFAULT_PANEL_MONTH


async def _panel_download(session: Any, cfg: dict, year: int, month: int) -> tuple[bytes | None, str]:
    """POST 查询（服务端记参）→ GET format=xlsx 下载；空响应/异常自动重试。

    审计 #29：返回 (body, source_file)——source_file 为响应头 Content-Disposition
    中的源文件名（如 expo_destino_2026_06.xls），供解析器以源文件为锚提取正确年份。

    返回 (None, "") 表示 3 次仍失败（调用方计 skipped/error）。
    """
    query_params = {k: str(v).format(year=year, month=month) for k, v in cfg["query_params"].items()}
    for attempt in range(1, 4):
        try:
            # 1) POST 查询：让服务端记住查询参数（下发 ipsessiondefault cookie）
            async with session.post(
                API_URL,
                data={"cmdaction": cfg["query_cmd"], **query_params, "width": "800"},
                timeout=aiohttp.ClientTimeout(total=60),
            ) as resp:
                await resp.read()
            # 2) GET 下载 xlsx（复用同一 session 的 cookie）
            source_file = ""
            async with session.get(
                f"{API_URL}?cmdaction={cfg['download_cmd']}&format=xlsx",
                timeout=aiohttp.ClientTimeout(total=60),
            ) as resp:
                if resp.status != 200:
                    logger.warning(
                        "INAC %s: download HTTP %d (attempt %d)",
                        cfg["panel_key"],
                        resp.status,
                        attempt,
                    )
                    await asyncio.sleep(2 * attempt)
                    continue
                body = await resp.read()
                source_file = _content_disposition_filename(resp.headers.get("Content-Disposition", ""))
            if len(body) > 500:
                return body, source_file
            logger.warning(
                "INAC %s: download empty (%dB) attempt %d, retrying",
                cfg["panel_key"],
                len(body),
                attempt,
            )
            await asyncio.sleep(2 * attempt)
        except Exception as exc:
            logger.warning(
                "INAC %s: download attempt %d failed: %s",
                cfg["panel_key"],
                attempt,
                exc,
            )
            await asyncio.sleep(2 * attempt)
    return None, ""


async def _fetch_panel_http(conn: sqlite3.Connection) -> tuple[int, int, int]:
    """新版纯 HTTP 面板抓取：逐表 POST 查询 → GET xlsx → 解析 → _insert_rows → fetch_state。

    返回 (inserted, skipped, errors)。单表失败不中断整体。

    2026-08-24 修复：
    - unavailable 面板（EXPO_P1 语义不匹配 / EXPO_P4 需 getmercados）→ 写 fetch_state
      row_count=0 的 skipped 记录 + 日志告警，不再假装成功。
    - FAENA_P2 品类细分：faena-especie 支持 categoria 参数 → 追加 Novillos/Vacas/Terneros/Toros。
    - FAENA_P1：faena-especie × 4 品类查询后按 month 合并 → inac_faena_bovinos_mensual。
    - replace=True 的面板用 OR REPLACE（EXPO_P5 快照、FAENA_P1 整年覆盖）。
    - _insert_rows 已改为按 cursor.rowcount 统计真实落库行数。
    """

    inserted = 0
    skipped = 0
    errors = 0

    try:
        async with guarded_session(headers={"User-Agent": UA}, trust_env=False) as session:
            year, month = await _panel_datos_iniciales(session)
            for cfg in _PANEL_HTTP_TABLES:
                panel_key = cfg["panel_key"]
                table_name = cfg["table"]
                try:
                    # ── 语义不可用面板：显式 skipped + fetch_state 记录 + 告警 ──
                    if cfg.get("unavailable"):
                        logger.warning(
                            "INAC %s: unavailable (%s)", panel_key, cfg.get("unavailable_reason", "no reason")
                        )
                        conn.execute(
                            "INSERT OR REPLACE INTO fetch_state "
                            "(source, dataset, slice_key, completed, row_count, updated_at, last_data_date) "
                            "VALUES (?, ?, ?, 0, 0, datetime('now'), NULL)",
                            (SOURCE, panel_key, "latest"),
                        )
                        conn.commit()
                        skipped += 1
                        continue

                    # ── FAENA_P1：faena-especie × 4 品类 → 按 month 合并 ──
                    if cfg.get("kind") == "faena_p1":
                        merged = await _fetch_faena_p1_merged(conn, session, cfg, year, month)
                        if not merged:
                            logger.warning("INAC %s: 0 rows merged, skipping", panel_key)
                            skipped += 1
                            continue
                        # 拦截未来月份占位行（INAC xlsx 全年预填）
                        merged = _filter_future_periods(merged)
                        _ensure_panel_table(conn, table_name, merged[0])
                        count = _insert_rows(conn, table_name, merged, replace=cfg.get("replace", False))
                        conn.execute(
                            "INSERT OR REPLACE INTO fetch_state "
                            "(source, dataset, slice_key, completed, row_count, updated_at, last_data_date) "
                            "VALUES (?, ?, ?, 0, ?, datetime('now'), NULL)",
                            (SOURCE, panel_key, "latest", count),
                        )
                        conn.commit()
                        inserted += count
                        logger.info("INAC %s (%s): %d rows -> %s", panel_key, cfg["query_cmd"], count, table_name)
                        await asyncio.sleep(0.5)
                        continue

                    body, source_file = await _panel_download(session, cfg, year, month)
                    if not body:
                        logger.warning("INAC %s: download failed after retries, skipping", panel_key)
                        skipped += 1
                        continue

                    rows = _parse_panel_xlsx(
                        body,
                        cfg["parser"],
                        {
                            "year": year,
                            "month": month,
                            "entity": cfg.get("entity", ""),
                            "entity_col": cfg.get("entity_col", ""),
                            "source_file": source_file,
                        },
                    )

                    # ── FAENA_P2 品类细分：同 cmdaction + categoria 参数，追加品类行 ──
                    for cat in cfg.get("categories", []):
                        cat_cfg = {
                            **cfg,
                            "query_params": {**cfg["query_params"], "categoria": cat},
                            "entity": cat,
                        }
                        cat_body, cat_source_file = await _panel_download(session, cat_cfg, year, month)
                        if not cat_body:
                            logger.warning("INAC %s: categoria=%s download failed", panel_key, cat)
                            continue
                        cat_rows = _parse_panel_xlsx(
                            cat_body,
                            cfg["parser"],
                            {
                                "year": year,
                                "month": month,
                                "entity": cat,
                                "entity_col": cfg.get("entity_col", ""),
                                "source_file": cat_source_file,
                            },
                        )
                        rows.extend(cat_rows)

                    # 拦截未来月份占位行（INAC xlsx 全年预填）：faena_*/expo_* 通用
                    rows = _filter_future_periods(rows)

                    if not rows:
                        logger.warning(
                            "INAC %s: 0 rows parsed from %d bytes, skipping",
                            panel_key,
                            len(body),
                        )
                        skipped += 1
                        continue

                    _ensure_panel_table(conn, table_name, rows[0])
                    count = _insert_rows(conn, table_name, rows, replace=cfg.get("replace", False))
                    conn.execute(
                        "INSERT OR REPLACE INTO fetch_state "
                        "(source, dataset, slice_key, completed, row_count, updated_at, last_data_date) "
                        "VALUES (?, ?, ?, 0, ?, datetime('now'), NULL)",
                        (SOURCE, panel_key, "latest", count),
                    )
                    conn.commit()
                    inserted += count
                    logger.info(
                        "INAC %s (%s): %d rows -> %s",
                        panel_key,
                        cfg["query_cmd"],
                        count,
                        table_name,
                    )
                except Exception as exc:
                    logger.error("INAC %s: %s", panel_key, exc)
                    errors += 1
                # 对 INAC 保持礼貌的请求间隔，避免抖动；仍远快于 Playwright 路径
                await asyncio.sleep(0.5)
    except Exception as exc:
        logger.error("INAC panel http fetch: %s", exc)
        errors += 1

    return inserted, skipped, errors


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# INAC Power BI 通道（inac_precios / inac_exportacion_destino）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#
# 背景（2026-08-30）：INAC 2026 改版把「价格」与「出口目的国」两块数据从 DIAEUtils xlsx
# 报表迁进了 Power BI publish-to-web 嵌入看板，原 xlsx 通道失效：
#   - inac_exportacion_destino：DIAEUtils 已无任何国家维度报表（8 变体命令全 0B 空体）
#   - inac_precios：`precios` 命令返 119KB 空壳 xlsx（仅标题行、零数据行）
#
# Power BI 的 publish-to-web（匿名嵌入）报告**不需要任何鉴权**，可纯 HTTP 取数：
#   - 真后端主机是 wabi-south-central-us-api.analysis.windows.net，不是 app.powerbi.com
#     （后者 /public/* 只返回 SPA 错误壳 HTML）
#   - 必需请求头只有 x-powerbi-resourcekey(=reportId) + referer: app.powerbi.com
#   - POST /public/reports/querydata?synchronous=true 提交 SemanticQuery 取数
#
# 一致性已验证（2026-08-30，重叠期 2022-01 ~ 2026-05）：
#   - inac_exportacion_destino：口径 = Nivel 1 == 'CARNE BOVINA' 的 Importe（千 USD）；
#     年度总量比值 旧/新 = 1.0000~1.0006；逐组 1871 组 <1% 占 95.2%、中位误差 0.03%；
#     国家名与库内历史**完全一致**（含 'REPÚBLICA POPULAR CHINA'），无需别名映射。
#   - inac_precios：周度序列按月内均值聚合；重叠 650 组 <1% 占 87.5%、<5% 占 100%、中位误差 0.35%。
#
# 采集红线：只做纯增量 upsert（INSERT OR IGNORE），绝不 DELETE 整表；
# 且跳过「当前月」——INAC 当月数据往往未结算完整，写入会造成前端看到假下跌。

# Power BI 后端主机（publish-to-web 匿名嵌入报告的 querydata 端点）
_PBI_HOST = "https://wabi-south-central-us-api.analysis.windows.net"

# reportId 取自页面 <iframe src="https://app.powerbi.com/view?r=<base64>"> 的 r 参数解 base64
_PBI_PRECIOS_REPORT = "22e6775c-0f85-42aa-b844-a3f9bf74a444"
_PBI_PRECIOS_MODEL = 11897909
_PBI_EXPO_REPORT = "38a6ef3b-292e-49ed-9269-28fbe48270e5"
_PBI_EXPO_MODEL = 13034085
# Informe de Faena（周度屠宰），页面 /innovaportal/v/18785/37/innova.bs/informe-de-faena
_PBI_FAENA_REPORT = "96710096-e272-42a9-a033-99e713d71135"
_PBI_FAENA_MODEL = 12204277

# ── 扩展覆盖：其余 6 个 INAC Power BI 报告（2026-08-30 接入）──
# 注意：Calendario 日期「层级」列（Año/Mes）在 dsr 中多返回 None（子total 行），
# 故统一改用 report 自带的 epoch Date 度量（或 Fecha 原始列）派生 year/month/week，
# 不在解析里依赖层级 Año/Mes 列。CUERO 实体已接入，inac_precios_cuero 现有数据至 2026 年，运行正常。
_PBI_EQUINOS_REPORT = "61cf5dd9-f435-4083-9e45-47a03a8c0d38"
_PBI_EQUINOS_MODEL = 12229107
_PBI_RHE_BOV_REPORT = "c3c73364-23df-44a0-a0e7-9121aaacd9fe"
_PBI_RHE_BOV_MODEL = 12355998
_PBI_RHE_OV_REPORT = "1bf61f0f-e7b8-410d-b9f3-19b78dcc8b19"
_PBI_RHE_OV_MODEL = 12454384
_PBI_MINORISTA_REPORT = "79ee10ed-f6ec-4f41-9065-527dd607fec1"
_PBI_MINORISTA_MODEL = 12228993
_PBI_GANADO_REPORT = "6f1d40c2-76fd-4168-89de-13519d0821d1"
_PBI_GANADO_MODEL = 12284169
# precio-del-cuero-fresco（新鲜皮革价格），模型实体 Datos / CUERO
_PBI_CUERO_REPORT = "48223998-50d3-4989-9238-31f1f273468b"
_PBI_CUERO_MODEL = 815278

# 周度屠宰：Power BI Categoría → 库内列名
# 与 inac_weekly_slaughter_bovinos / _ovinos 的品类列一一对应（2026-08-30 核对）。
_PBI_FAENA_BOV_CAT: dict[str, str] = {
    "Novillo": "novillos",
    "Vaca": "vacas",
    "Vaquillona": "vaquillonas",
    "Terneros": "terneros",
    "Toros": "toros",
}
_PBI_FAENA_OV_CAT: dict[str, str] = {
    "Borregos": "borregos",
    "Capones": "capones",
    "Carneros": "carneros",
    "Corderos": "corderos",
    "Ovejas": "ovejas",
}

# Power BI 价格类别 → 库内 (categoria, tipo_precio)
# 2026-08-30 核对：这 10 个类别与库内 inac_precios 现有 14 个 (categoria, tipo_precio)
# 组合中的 10 个一一对应，重叠期匹配度见上文。
# 未映射的 9 个 PBI 类别（Novillo 45 días a levantar / en pre-dressing / Cordero Campo 等）
# 在库内无对应口径，不写入（避免污染既有语义）。
_PBI_PRECIO_CAT_MAP: dict[str, tuple[str, str]] = {
    "Novillo en 4ta bza.": ("Novillos gordos", "Cuarta balanza"),
    "Novillo en pie": ("Novillos gordos", "En pie"),
    "Novillo Campo 4ta bza.": ("Novillos campo", "Cuarta balanza"),
    "Vaca en 4ta bza.": ("Vacas gordas", "Cuarta balanza"),
    "Vaca en pie": ("Vacas gordas", "En pie"),
    "Vaquillona en 4ta bza.": ("Vaquillonas gordas", "Cuarta balanza"),
    "Vaquillona en pie": ("Vaquillonas gordas", "En pie"),
    "Vaquillona Campo 4ta bza.": ("Vaquillonas campo", "Cuarta balanza"),
    "Cordero en Gancho": ("Corderos", "En gancho"),
    "Oveja en Gancho": ("Ovejas", "En gancho"),
}

# 每个映射对应的取值列（4ta bza / en gancho 取 4ta 列，en pie 取 pie 列）
_PBI_PRECIO_VALUE_COL = {
    "Cuarta balanza": "precios en 4ta bza USD/Kg.",
    "En gancho": "precios en 4ta bza USD/Kg.",
    "En pie": "precios en pie USD/Kg.",
}


def _pbi_decode_dsr(ds: dict) -> list[list[Any]]:
    """把 Power BI dsr 的 DS 段解码成二维行。

    dsr 采用**增量编码**（省带宽）：每行的 C 数组只携带相对上一行发生变化的值，
    其余列靠 R 位图（沿用上一行）/ Ø 位图（null）还原；字符串列是整数索引，
    需用 DS.ValueDicts[DN] 反查。不解码会读到残缺数据（前几行看着正常，后面全错位）。

    路径：dsr["DS"][0]["PH"][0][<动态key>]，首元素的 S 是列描述符。
    """
    try:
        ph = ds["PH"][0]
        dm = ph[next(iter(ph))]
    except (KeyError, IndexError, TypeError):
        return []
    if not dm or not isinstance(dm[0], dict) or "S" not in dm[0]:
        return []

    desc = dm[0]["S"]
    cols = [d.get("N") for d in desc]
    dn_map = {d.get("N"): d.get("DN") for d in desc}
    value_dicts = ds.get("ValueDicts") or {}

    prev: list[Any] = [None] * len(cols)
    rows: list[list[Any]] = []
    # dm[0] 是列描述符（只有 S），从 dm[1] 起才是数据行
    for item in dm[1:]:
        cvals = item.get("C") or []
        rmask = item.get("R") or 0
        omask = item.get("Ø") or 0
        row: list[Any] = []
        ci = 0
        for i in range(len(cols)):
            bit = 1 << i
            if omask & bit:
                row.append(None)
            elif rmask & bit:
                row.append(prev[i])
            else:
                row.append(cvals[ci] if ci < len(cvals) else None)
                ci += 1
        prev = row
        rows.append(row)

    # 字典列：整数索引 → 字符串
    for i, cname in enumerate(cols):
        dn = dn_map.get(cname)
        if not dn or dn not in value_dicts:
            continue
        table = value_dicts[dn]
        for r in rows:
            v = r[i]
            if isinstance(v, int) and not isinstance(v, bool) and 0 <= v < len(table):
                r[i] = table[v]
    return rows


def _pbi_num(v: Any) -> float | None:
    """Power BI 数值列常以字符串返回（decimal 保真），统一转 float。

    INAC 西语数据源的十进制用逗号（'3,863' = 3.863），须先剥离逗号再转 float，
    否则会抛 ValueError 被判成 None 丢失数据。
    """
    if v is None:
        return None
    if isinstance(v, str):
        # INAC 西语数据源以逗号作十进制（'3,863' = 3.863），必须替换成点；
        # 若直接删逗号会变成 3863（1000× 膨胀），实测 rhe_ov 的 4ta balanza 价因此错成 5685。
        s = v.strip().replace(",", ".")
        if not s:
            return None
        v = s
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _pbi_build_command(query: dict, n_projections: int, window: int = 300000) -> dict:
    """把 SemanticQuery 包装成 querydata 需要的 SemanticQueryDataShapeCommand。"""
    return {
        "Commands": [
            {
                "SemanticQueryDataShapeCommand": {
                    "Query": query,
                    "Binding": {
                        "Primary": {"Groupings": [{"Projections": list(range(n_projections))}]},
                        "DataReduction": {"DataVolume": 4, "Primary": {"Window": {"Count": window}}},
                        "Version": 1,
                    },
                    "ExecutionMetricsKind": 1,
                }
            }
        ]
    }


async def _pbi_querydata(
    session: Any, report_id: str, model_id: int, query: dict, n_projections: int, label: str
) -> list[list[Any]]:
    """执行 Power BI querydata，返回解码后的二维行；失败返回 []。

    注意：不要塞 ApplicationContext——实测塞占位 DatasetId 反而让查询静默返回空。
    """
    import aiohttp

    body = {
        "version": "1.0.0",
        "queries": [{"Query": _pbi_build_command(query, n_projections), "QueryId": ""}],
        "cancelQueries": [],
        "modelId": model_id,
    }
    headers = {
        "User-Agent": UA,
        "content-type": "application/json;charset=UTF-8",
        "x-powerbi-resourcekey": report_id,
        "referer": "https://app.powerbi.com/",
        "origin": "https://app.powerbi.com",
        "accept": "application/json, text/plain, */*",
    }
    try:
        async with session.post(
            f"{_PBI_HOST}/public/reports/querydata?synchronous=true",
            data=json.dumps(body),
            headers=headers,
            timeout=aiohttp.ClientTimeout(total=180),
        ) as resp:
            if resp.status != 200:
                logger.warning("INAC PBI %s: HTTP %d", label, resp.status)
                return []
            payload = json.loads(await resp.text())
    except Exception as exc:
        logger.warning("INAC PBI %s: request failed: %s", label, exc)
        return []

    try:
        dsr = payload["results"][0]["result"]["data"]["dsr"]
    except (KeyError, IndexError, TypeError):
        logger.warning("INAC PBI %s: 响应无 dsr", label)
        return []
    if "DataShapes" in dsr:
        err = json.dumps(dsr, ensure_ascii=False)[:300]
        logger.warning("INAC PBI %s: 服务端拒绝 %s", label, err)
        return []

    ds = dsr["DS"][0]
    rows = _pbi_decode_dsr(ds)
    logger.info("INAC PBI %s: %d rows", label, len(rows))
    return rows


async def _fetch_powerbi_precios(conn: sqlite3.Connection, session: Any) -> tuple[int, int]:
    """Power BI 通道拉取 inac_precios（周度价格 → 按月内均值聚合成月度）。

    与库内历史口径对齐：重叠期 650 组，<1% 占 87.5%、<5% 占 100%、中位误差 0.35%。
    只写入早于「当前月」的月份（当月未结算完整，写入会造成假下跌）。

    返回 (候选行数, 新插入行数)。调用方据此区分「上游空」与「数据已最新」，
    避免把「0 新增」笼统记成失败（本项目 fetch 成功判定的历史坑）。
    """
    src = {"SourceRef": {"Source": "s"}}
    query = {
        "Version": 2,
        "From": [{"Name": "s", "Entity": "serie de precios global", "Type": 0}],
        "Select": [
            {"Column": {"Expression": src, "Property": "FECHA"}, "Name": "fecha"},
            {"Column": {"Expression": src, "Property": "Categoría."}, "Name": "categoria"},
            {
                "Aggregation": {
                    "Expression": {"Column": {"Expression": src, "Property": "precios en 4ta bza USD/Kg."}},
                    "Function": 1,
                },
                "Name": "p4ta",
            },
            {
                "Aggregation": {
                    "Expression": {"Column": {"Expression": src, "Property": "precios en pie USD/Kg."}},
                    "Function": 1,
                },
                "Name": "ppie",
            },
        ],
    }
    raw = await _pbi_querydata(session, _PBI_PRECIOS_REPORT, _PBI_PRECIOS_MODEL, query, 4, "precios")
    if not raw:
        return 0, 0

    # 周度 → (categoria, tipo_precio, year, month) 桶
    buckets: dict[tuple[str, str, int, int], list[float]] = {}
    for r in raw:
        ts, cat_raw, p4ta, ppie = (r + [None] * 4)[:4]
        mapping = _PBI_PRECIO_CAT_MAP.get(str(cat_raw).strip() if cat_raw else "")
        if not mapping:
            continue
        categoria, tipo_precio = mapping
        val = _pbi_num(p4ta if tipo_precio != "En pie" else ppie)
        if not val or val <= 0 or not isinstance(ts, (int, float)) or ts <= 0:
            continue
        dt_ = datetime.fromtimestamp(ts / 1000)
        buckets.setdefault((categoria, tipo_precio, dt_.year, dt_.month), []).append(val)

    if not buckets:
        logger.warning("INAC PBI precios: 无可用桶")
        return 0, 0

    monthly = {k: round(sum(v) / len(v), 4) for k, v in buckets.items()}

    # 当月数据未结算完整 → 跳过（下月再补）
    now = datetime.now()
    cutoff = (now.year, now.month)
    skipped_months = {k[:2] and (k[2], k[3]) for k in monthly if (k[2], k[3]) >= cutoff}

    rows: list[dict[str, Any]] = []
    scraped = now.strftime("%Y-%m-%d %H:%M:%S")
    for (categoria, tipo_precio, year, month), value in sorted(monthly.items()):
        if (year, month) >= cutoff:
            continue
        prev = monthly.get((categoria, tipo_precio, year - 1, month))
        if prev is None:
            cur = conn.execute(
                "SELECT value FROM inac_precios WHERE categoria=? AND tipo_precio=? AND year=? AND month=?",
                (categoria, tipo_precio, year - 1, month),
            ).fetchone()
            prev = float(cur[0]) if cur and cur[0] else None
        variacion = None
        if prev:
            variacion = f"{(value / prev - 1) * 100:.2f}".replace(".", ",") + "%"
        rows.append(
            {
                "categoria": categoria,
                "tipo_precio": tipo_precio,
                "year": year,
                "month": month,
                "value": value,
                "prev_year_value": round(prev, 4) if prev else None,
                "variacion_pct": variacion,
                "source_year": year,
                "scraped_at": scraped,
                "datasource": "INAC_Uruguay",
                "dataset": "inac",
            }
        )

    if not rows:
        logger.warning("INAC PBI precios: 过滤后 0 行（跳过月份 %s）", sorted(skipped_months))
        return 0, 0

    count = _insert_rows(conn, "inac_precios", rows, replace=False)
    logger.info(
        "INAC PBI precios: %d 候选行 → 新插入 %d 行（跳过当月及后续 %s）",
        len(rows),
        count,
        sorted(skipped_months),
    )
    return len(rows), count


async def _fetch_powerbi_expo_destino(conn: sqlite3.Connection, session: Any) -> tuple[int, int]:
    """Power BI 通道拉取 inac_exportacion_destino（牛价出口目的国月度金额）。

    口径：Nivel 1 == 'CARNE BOVINA' 的 Importe（千 USD）。
    与库内历史对齐：年度总量比值 1.0000~1.0006；逐组 1871 组中位误差 0.03%。
    国家名与库内历史完全一致（含 'REPÚBLICA POPULAR CHINA'），无需别名映射。

    返回 (候选行数, 新插入行数)。
    """
    c = {"SourceRef": {"Source": "c"}}
    f = {"SourceRef": {"Source": "f"}}
    query = {
        "Version": 2,
        "From": [
            {"Name": "c", "Entity": "CumplidoEstadistico", "Type": 0},
            {"Name": "f", "Entity": "Fechas", "Type": 0},
        ],
        "Select": [
            {"Column": {"Expression": f, "Property": "Año"}, "Name": "anio"},
            {"Column": {"Expression": f, "Property": "Mes Numero"}, "Name": "mes"},
            {"Column": {"Expression": c, "Property": "País"}, "Name": "pais"},
            {
                "Aggregation": {
                    "Expression": {"Column": {"Expression": c, "Property": "Importe"}},
                    "Function": 0,
                },
                "Name": "importe",
            },
        ],
        # 口径锁定：只要牛肉（含冷藏 + 肉制品），排除羊肉/马肉/内脏/副产品。
        # 不加此过滤会混入其他物种 → 与历史值偏差约 60%（已实测）。
        "Where": [
            {
                "Condition": {
                    "Comparison": {
                        "ComparisonKind": 0,
                        "Left": {"Column": {"Expression": c, "Property": "Nivel 1"}},
                        "Right": {"Literal": {"Value": "'CARNE BOVINA'"}},
                    }
                }
            }
        ],
    }
    raw = await _pbi_querydata(session, _PBI_EXPO_REPORT, _PBI_EXPO_MODEL, query, 4, "expo-destino")
    if not raw:
        return 0, 0

    now = datetime.now()
    cutoff = (now.year, now.month)

    agg: dict[tuple[int, int, str], float] = {}
    for r in raw:
        year, month, pais, importe = (r + [None] * 4)[:4]
        if not isinstance(year, int) or not isinstance(month, int) or not pais:
            continue
        name = str(pais).strip().upper()
        if not name or name == "TOTAL":
            continue  # 库内历史含 TOTAL 汇总伪行，新通道不产出
        val = _pbi_num(importe)
        if val is None:
            continue
        agg[(year, month, name)] = agg.get((year, month, name), 0.0) + val

    rows: list[dict[str, Any]] = []
    # imported_at：新抓取补写（库内该列此前冻结为 legacy 初始导入值，见审计 #imported_at）
    now_iso = datetime.now().isoformat()
    for (year, month, pais), value in sorted(agg.items()):
        if (year, month) >= cutoff:
            continue  # 当月未结算完整，跳过
        rows.append(
            {
                "year": year,
                "month": month,
                "pais": pais,
                "value": round(value, 4),
                "source_file": f"powerbi:exportaciones/{_PBI_EXPO_REPORT}",
                "datasource": "INAC_Uruguay",
                "dataset": "inac_expo",
                "imported_at": now_iso,
            }
        )

    if not rows:
        logger.warning("INAC PBI expo-destino: 过滤后 0 行")
        return 0, 0

    count = _insert_rows(conn, "inac_exportacion_destino", rows, replace=False)
    logger.info("INAC PBI expo-destino: %d 候选行 → 新插入 %d 行", len(rows), count)
    return len(rows), count


async def _fetch_powerbi_expo_mercados(conn: sqlite3.Connection, session: Any) -> tuple[int, int]:
    """Power BI 通道拉取 inac_exportacion_mercados（出口市场月度 YTD 累计）。

    替代已停发的 exportacion-mercados xlsx 面板（getmercados 返 26B 空体，直接下载
    仅有 Total=0 无市场行）。

    口径（2026-09-04 实测核对，与库内历史重叠期 ratio 0.994~1.006 一致）：
      - 只取 Nivel 1 == 'CARNE BOVINA'（排除羊肉/马肉/内脏/副产品）
      - Importe（千 USD）与 Peso Canal（吨）按 Mercado 维度聚合
      - 单月值累加为 YTD 累计值，与库内历史口径对齐
      - Mercado 名与库内历史完全一致（AFRICA/ASIA/MERCOSUR/OCEANIA/
        RESTO DE AMERICA/RESTO DE EUROPA/UNION EUROPEA/USMCA）

    只写入早于「当前月」的月份（当月未结算完整，写入会造成假下跌）。
    经 _insert_rows（OR IGNORE + UNIQUE(year,month,mercado,valor)）去重，补增量。

    返回 (候选行数, 新插入行数)。
    """
    c = {"SourceRef": {"Source": "c"}}
    f = {"SourceRef": {"Source": "f"}}
    query = {
        "Version": 2,
        "From": [
            {"Name": "c", "Entity": "CumplidoEstadistico", "Type": 0},
            {"Name": "f", "Entity": "Fechas", "Type": 0},
        ],
        "Select": [
            {"Column": {"Expression": f, "Property": "Año"}, "Name": "anio"},
            {"Column": {"Expression": f, "Property": "Mes Numero"}, "Name": "mes"},
            {"Column": {"Expression": c, "Property": "Mercado"}, "Name": "mercado"},
            {
                "Aggregation": {
                    "Expression": {"Column": {"Expression": c, "Property": "Importe"}},
                    "Function": 0,
                },
                "Name": "importe",
            },
            {
                "Aggregation": {
                    "Expression": {"Column": {"Expression": c, "Property": "Peso Canal"}},
                    "Function": 0,
                },
                "Name": "peso",
            },
        ],
        "Where": [
            {
                "Condition": {
                    "Comparison": {
                        "ComparisonKind": 0,
                        "Left": {"Column": {"Expression": c, "Property": "Nivel 1"}},
                        "Right": {"Literal": {"Value": "'CARNE BOVINA'"}},
                    }
                }
            }
        ],
    }
    raw = await _pbi_querydata(session, _PBI_EXPO_REPORT, _PBI_EXPO_MODEL, query, 5, "expo-mercados")
    if not raw:
        return 0, 0

    # 单月聚合：同 (年, 月, 市场) 多行（如市场下细分）累加
    monthly: dict[tuple[int, int, str], list[float]] = {}
    for r in raw:
        year, month, mercado, imp, peso = (r + [None] * 5)[:5]
        if not isinstance(year, int) or not isinstance(month, int) or not mercado:
            continue
        name = str(mercado).strip().upper()
        if not name:
            continue
        impv, pesov = _pbi_num(imp), _pbi_num(peso)
        key = (year, month, name)
        bucket = monthly.setdefault(key, [0.0, 0.0])
        bucket[0] += impv or 0.0
        bucket[1] += pesov or 0.0

    if not monthly:
        logger.warning("INAC PBI expo-mercados: 上游返回 0 个（年,月,市场）")
        return 0, 0

    # YTD 累计（2026-09-04 与库内历史 ratio 0.994~1.006 验证）：
    # Power BI 返回的是单月值（含 Fechas 的 Año/Mes 后按 Importe/Peso sum），
    # 库内历史是逐月 YTD 累计（如 2026-05 的 ASIA=387577 为 1..5 月累计）。
    # 因此把 (y, m) 的当月值累加到所有 mm>=m 的月份，得到 (y, mm) 的 YTD 序列，
    # 与验证脚本 _tmp_pbi_ytd 的口径完全一致。
    now = datetime.now()
    cutoff = (now.year, now.month)

    ytd: dict[tuple[int, int, str], list[float]] = {}
    for (year, month, name), (impv, pesov) in monthly.items():
        for mm in range(month, 13):
            key = (year, mm, name)
            bucket = ytd.setdefault(key, [0.0, 0.0])
            bucket[0] += impv
            bucket[1] += pesov

    rows: list[dict[str, Any]] = []
    # imported_at：新抓取补写（库内该列此前冻结为 legacy 初始导入值，见审计 #imported_at）
    now_iso = datetime.now().isoformat()
    for (year, month, name), (imp_ytd, peso_ytd) in sorted(ytd.items()):
        if (year, month) >= cutoff:
            continue  # 当月及未来月份未结算完整，跳过（假下跌）
        if not (imp_ytd or peso_ytd):
            continue
        rows.append(
            {
                "year": year,
                "month": month,
                "mercado": name,
                "valor": "dolares",
                "value": round(imp_ytd, 2),
                "source_file": f"powerbi:expo_mercados/{_PBI_EXPO_REPORT}",
                "datasource": "INAC_Uruguay",
                "dataset": "inac_expo",
                "imported_at": now_iso,
            }
        )
        rows.append(
            {
                "year": year,
                "month": month,
                "mercado": name,
                "valor": "pc",
                "value": round(peso_ytd, 2),
                "source_file": f"powerbi:expo_mercados/{_PBI_EXPO_REPORT}",
                "datasource": "INAC_Uruguay",
                "dataset": "inac_expo",
                "imported_at": now_iso,
            }
        )

    if not rows:
        return 0, 0

    count = _insert_rows(conn, "inac_exportacion_mercados", rows, replace=False)
    logger.info("INAC PBI expo-mercados: %d 候选行 → 新插入 %d 行", len(rows), count)
    return len(rows), count


async def _fetch_powerbi_weekly_slaughter(conn: sqlite3.Connection, session: Any) -> tuple[int, int]:
    """Power BI 通道拉取周度屠宰头数（inac_weekly_slaughter_bovinos / _ovinos）。

    主采通道（周度屠宰 xlsx 直链 evolucion-semanal-de-faena.xlsx 于 2026-09-08 复核 HTTP 200
    仍在线，但仅作备用；Power BI 为主源）。

    口径（2026-08-30 核对，重叠 188 周）：
      - 只取 Especie ∈ {Bovinos, Ovinos}（报告还含 Aves/Suinos/Equinos，
        不过滤会让周总量虚高 20 倍）
      - 按 (周起始, 周结束, Categoría) 聚合 Medidas.Cabezas
      - 周定义与库内一致：周日起、周六止
      - 按周总头数 <1% 占 89.4%、<5% 占 97.3%、中位误差 0.0000

    返回 (候选行数, 新插入行数)。
    """
    m = {"SourceRef": {"Source": "m"}}
    c = {"SourceRef": {"Source": "c"}}
    k = {"SourceRef": {"Source": "k"}}
    query = {
        "Version": 2,
        "From": [
            {"Name": "m", "Entity": "Medidas", "Type": 0},
            {"Name": "c", "Entity": "Calendario", "Type": 0},
            {"Name": "k", "Entity": "Clasificacion", "Type": 0},
        ],
        "Select": [
            {"Column": {"Expression": c, "Property": "SemanaFchIni"}, "Name": "sem_ini"},
            {"Column": {"Expression": c, "Property": "SemanaFchFin"}, "Name": "sem_fin"},
            {"Column": {"Expression": k, "Property": "Especie"}, "Name": "especie"},
            {"Column": {"Expression": k, "Property": "Categoría"}, "Name": "categoria"},
            # Cabezas 是**度量**不是列，必须用 Measure 引用（用 Column 会报
            # CouldNotResolveSemanticQueryDefinition）
            {"Measure": {"Expression": m, "Property": "Cabezas"}, "Name": "cabezas"},
        ],
    }
    raw = await _pbi_querydata(session, _PBI_FAENA_REPORT, _PBI_FAENA_MODEL, query, 5, "faena-semanal")
    if not raw:
        return 0, 0

    def to_date(v: Any) -> str:
        # 必须用 UTC：库内历史行是 UTC 午夜（'2026-08-09 00:00:00'），
        # 用本地时区会偏移 8 小时，导致已存在的周被当成新周重复插入。
        if not isinstance(v, (int, float)) or v <= 0:
            return ""
        return datetime.fromtimestamp(v / 1000, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    # (start, end) → {列名: 头数}
    bov: dict[tuple[str, str], dict[str, float]] = {}
    ov: dict[tuple[str, str], dict[str, float]] = {}
    for r in raw:
        ini, fin, esp, cat, cab = (r + [None] * 5)[:5]
        start, end = to_date(ini), to_date(fin)
        # 前若干行是 Power BI 的层级小计（周维度为 None），必须丢弃
        if not start or not end:
            continue
        especie = str(esp).strip() if esp else ""
        categoria = str(cat).strip() if cat else ""
        val = _pbi_num(cab)
        if val is None:
            continue
        bucket: dict[tuple[str, str], dict[str, float]] | None = None
        col = ""
        if especie == "Bovinos":
            bucket, col = bov, _PBI_FAENA_BOV_CAT.get(categoria, "")
        elif especie == "Ovinos":
            bucket, col = ov, _PBI_FAENA_OV_CAT.get(categoria, "")
        # 注意：bucket 初始是空 dict，`not bucket` 恒为真 —— 必须用 `is None` 判空，
        # 否则第一条数据永远填不进去（实测表现为"无牛羊数据"）。
        if bucket is None or not col:
            continue
        bucket.setdefault((start, end), {}).setdefault(col, 0.0)
        bucket[(start, end)][col] += val

    if not bov and not ov:
        logger.warning("INAC PBI faena-semanal: 无牛羊数据")
        return 0, 0

    inserted = 0
    candidate = 0
    for table, bucket, cats in (
        ("inac_weekly_slaughter_bovinos", bov, _PBI_FAENA_BOV_CAT),
        ("inac_weekly_slaughter_ovinos", ov, _PBI_FAENA_OV_CAT),
    ):
        rows: list[dict[str, Any]] = []
        for (start, end), vals in sorted(bucket.items()):
            # 表无 UNIQUE 约束，仅靠 row_hash 去重 → 已存在的周直接跳过，
            # 避免上游修订同一周数值时插入重复行。
            exists = conn.execute(
                f'SELECT 1 FROM "{table}" WHERE start_date=? AND end_date=? LIMIT 1',
                (start, end),
            ).fetchone()
            if exists:
                continue
            row: dict[str, Any] = {"start_date": start, "end_date": end}
            total = 0.0
            for col in cats.values():
                v = vals.get(col)
                row[col] = str(v) if v is not None else None  # 库内该列为 TEXT
                if v:
                    total += v
            row["total"] = str(total) if total else None
            row["datasource"] = "INAC_Uruguay"
            row["dataset"] = "inac"
            rows.append(row)
        if not rows:
            continue
        candidate += len(rows)
        inserted += _insert_rows(conn, table, rows, replace=False)
        logger.info("INAC PBI %s: %d 候选周 → 新插入 %d 周", table, len(rows), inserted)

    return candidate, inserted


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 扩展覆盖：其余 6 个 INAC Power BI 报告（2026-08-30 接入）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 西语月份名 → 数字（含全称 / 3 字母缩写 / 小写，覆盖 INAC 各报告返回格式）。
_PBI_MONTH_MAP: dict[str, int] = {
    "enero": 1,
    "ene": 1,
    "febrero": 2,
    "feb": 2,
    "marzo": 3,
    "mar": 3,
    "abril": 4,
    "abr": 4,
    "mayo": 5,
    "may": 5,
    "junio": 6,
    "jun": 6,
    "julio": 7,
    "jul": 7,
    "agosto": 8,
    "ago": 8,
    "septiembre": 9,
    "sep": 9,
    "sept": 9,
    "octubre": 10,
    "oct": 10,
    "noviembre": 11,
    "nov": 11,
    "diciembre": 12,
    "dic": 12,
}


def _pbi_epoch_to_ym(v: Any) -> tuple[int, int] | None:
    """Power BI epoch（毫秒）转 (year, month)，失败返回 None。

    与周度屠宰一致用 UTC，避免本地时区偏移导致月份/周归属错位。
    """
    if not isinstance(v, (int, float)) or v <= 0:
        return None
    try:
        dt = datetime.fromtimestamp(v / 1000, tz=timezone.utc)
    except (OverflowError, OSError, ValueError):
        return None
    return dt.year, dt.month


def _pbi_month_from_name(m: Any) -> int | None:
    """西语月份名/缩写 → 数字，已是数字直接返回，其余 None。"""
    if m is None:
        return None
    if isinstance(m, (int, float)):
        iv = int(m)
        return iv if 1 <= iv <= 12 else None
    s = str(m).strip().lower()
    return _PBI_MONTH_MAP.get(s)


async def _fetch_powerbi_equinos(conn: sqlite3.Connection, session: Any) -> tuple[int, int]:
    """Power BI 通道拉取 inac_precios_equinos（马匹价格 $/Kg en pie，月度）。

    实体 SIMFaenaCV（按 ParametroPeso '>=380' 过滤）+ 度量 Medidas.$/Kg en pie。
    Año/Mes 在 dsr 增量编码里多返回 None（层级小计行），丢弃后由真实行携带；
    Mes 返回西语名 → 映射数字。
    """
    s = {"SourceRef": {"Source": "s"}}
    m = {"SourceRef": {"Source": "m"}}
    query = {
        "Version": 2,
        "From": [{"Name": "s", "Entity": "SIMFaenaCV", "Type": 0}, {"Name": "m", "Entity": "Medidas", "Type": 0}],
        "Select": [
            {"Column": {"Expression": s, "Property": "Año"}, "Name": "anio"},
            {"Column": {"Expression": s, "Property": "Mes"}, "Name": "mes"},
            {"Measure": {"Expression": m, "Property": "$/Kg en pie"}, "Name": "kg_price"},
        ],
        "Where": [
            {
                "Condition": {
                    "In": {
                        "Expressions": [{"Column": {"Expression": s, "Property": "ParametroPeso"}}],
                        "Values": [[{"Literal": {"Value": "'>=380'"}}]],
                    }
                }
            }
        ],
    }
    raw = await _pbi_querydata(session, _PBI_EQUINOS_REPORT, _PBI_EQUINOS_MODEL, query, 3, "equinos")
    if not raw:
        return 0, 0
    now = datetime.now()
    cutoff = (now.year, now.month)
    rows = []
    for r in raw:
        year, month, kg = (r + [None] * 3)[:3]
        y = _pbi_num(year)
        mnum = _pbi_month_from_name(month)
        val = _pbi_num(kg)
        # Año 为 None 的层级小计行直接丢弃
        if y is None or mnum is None or val is None:
            continue
        if (int(y), mnum) >= cutoff:
            continue
        rows.append(
            {
                "year": int(y),
                "month": mnum,
                "kg_price_usd": round(val, 6),
                "datasource": "INAC_Uruguay",
                "dataset": "inac",
            }
        )
    if not rows:
        return 0, 0
    _ensure_panel_table(
        conn, "inac_precios_equinos", {"year": 0, "month": 0, "kg_price_usd": 0.0, "datasource": "", "dataset": ""}
    )
    inserted = _insert_rows(conn, "inac_precios_equinos", rows)
    logger.info("INAC PBI equinos: %d 候选 → 新插入 %d", len(rows), inserted)
    return len(rows), inserted


async def _fetch_powerbi_rhe_bovinos(conn: sqlite3.Connection, session: Any) -> tuple[int, int]:
    """Power BI 通道拉取 inac_rhe_bovinos（活牛参考价 RHE 周度指标，2005 起）。

    实体 Hoja1：Fecha Hasta(epoch)/Año/Semana/RHE Novillo(+Hist)/RHE Vaca(+Hist)。
    周度：仅写入严格早于今日的完整周（当前周未结算完整，跳过）。
    """
    h = {"SourceRef": {"Source": "h"}}
    query = {
        "Version": 2,
        "From": [{"Name": "h", "Entity": "Hoja1", "Type": 0}],
        "Select": [
            {"Column": {"Expression": h, "Property": "Fecha Hasta"}, "Name": "fecha_hasta"},
            {"Column": {"Expression": h, "Property": "Año"}, "Name": "anio"},
            {"Column": {"Expression": h, "Property": "Semana"}, "Name": "semana"},
            {"Column": {"Expression": h, "Property": "RHE Novillo"}, "Name": "rhe_novillo"},
            {"Column": {"Expression": h, "Property": "RHE Novillo Hist"}, "Name": "rhe_novillo_hist"},
            {"Column": {"Expression": h, "Property": "RHE Vaca"}, "Name": "rhe_vaca"},
            {"Column": {"Expression": h, "Property": "RHE Vaca Hist"}, "Name": "rhe_vaca_hist"},
        ],
    }
    raw = await _pbi_querydata(session, _PBI_RHE_BOV_REPORT, _PBI_RHE_BOV_MODEL, query, 7, "rhe-bov")
    if not raw:
        return 0, 0
    now_utc = datetime.now(tz=timezone.utc)
    rows = []
    for r in raw:
        ini, anio, semana, *rest = (r + [None] * 7)[:7]
        rhe_n, rhe_nh, rhe_v, rhe_vh = rest
        ym = _pbi_epoch_to_ym(ini)
        if ym is None:
            continue  # 层级小计行（无日期）
        dt = datetime.fromtimestamp(ini / 1000, tz=timezone.utc)
        if dt >= now_utc:
            continue  # 当前/未来周未结算完整
        rows.append(
            {
                "date": dt.strftime("%Y-%m-%d %H:%M:%S"),
                "year": ym[0],
                "week": int(_pbi_num(semana) or 0),
                "rhe_novillo": round(_pbi_num(rhe_n), 6) if _pbi_num(rhe_n) is not None else None,
                "rhe_novillo_hist": round(_pbi_num(rhe_nh), 6) if _pbi_num(rhe_nh) is not None else None,
                "rhe_vaca": round(_pbi_num(rhe_v), 6) if _pbi_num(rhe_v) is not None else None,
                "rhe_vaca_hist": round(_pbi_num(rhe_vh), 6) if _pbi_num(rhe_vh) is not None else None,
                "datasource": "INAC_Uruguay",
                "dataset": "inac",
            }
        )
    if not rows:
        return 0, 0
    _ensure_panel_table(
        conn,
        "inac_rhe_bovinos",
        {
            "date": "",
            "year": 0,
            "week": 0,
            "rhe_novillo": 0.0,
            "rhe_novillo_hist": 0.0,
            "rhe_vaca": 0.0,
            "rhe_vaca_hist": 0.0,
            "datasource": "",
            "dataset": "",
        },
    )
    inserted = _insert_rows(conn, "inac_rhe_bovinos", rows)
    logger.info("INAC PBI rhe-bov: %d 候选 → 新插入 %d", len(rows), inserted)
    return len(rows), inserted


async def _fetch_powerbi_rhe_ovinos(conn: sqlite3.Connection, session: Any) -> tuple[int, int]:
    """Power BI 通道拉取 inac_rhe_ovinos（绵羊/活牛参考价月度指标）。

    实体 BDD mensual：Año/Mes/Fecha(epoch)/Cordero·Oveja USD/kg en gancho/
    Novillo·Vaca·Vaquillona USD/Kg 4ta balanza。
    """
    b = {"SourceRef": {"Source": "b"}}
    query = {
        "Version": 2,
        "From": [{"Name": "b", "Entity": "BDD mensual", "Type": 0}],
        "Select": [
            {"Column": {"Expression": b, "Property": "Año"}, "Name": "anio"},
            {"Column": {"Expression": b, "Property": "Mes"}, "Name": "mes"},
            {"Column": {"Expression": b, "Property": "Fecha"}, "Name": "fecha"},
            {"Column": {"Expression": b, "Property": "Cordero USD/kg en gancho"}, "Name": "cordero"},
            {"Column": {"Expression": b, "Property": "Oveja USD/kg en gancho"}, "Name": "oveja"},
            {"Column": {"Expression": b, "Property": "Novillo gordo USD/Kg 4ta balanza"}, "Name": "novillo"},
            {"Column": {"Expression": b, "Property": "Vaca USD/Kg 4ta balanza"}, "Name": "vaca"},
            {"Column": {"Expression": b, "Property": "Vaquillona USD/Kg 4ta balanza"}, "Name": "vaquillona"},
        ],
    }
    raw = await _pbi_querydata(session, _PBI_RHE_OV_REPORT, _PBI_RHE_OV_MODEL, query, 8, "rhe-ov")
    if not raw:
        return 0, 0
    now = datetime.now()
    cutoff = (now.year, now.month)
    rows = []
    for r in raw:
        anio, mes, fecha, cor, ov, nov, vac, vaq = (r + [None] * 8)[:8]
        ym = _pbi_epoch_to_ym(fecha)
        y = _pbi_num(anio)
        mnum = _pbi_month_from_name(mes)
        # Fecha 为 None 的层级小计行丢弃；同时用 año/mes 兜底年/月
        if ym is None and (y is None or mnum is None):
            continue
        year = ym[0] if ym else int(y)
        month = ym[1] if ym else mnum
        if (year, month) >= cutoff:
            continue
        rows.append(
            {
                "year": year,
                "month": month,
                "cordero_gancho_usd_kg": round(_pbi_num(cor), 6) if _pbi_num(cor) is not None else None,
                "oveja_gancho_usd_kg": round(_pbi_num(ov), 6) if _pbi_num(ov) is not None else None,
                "novillo_4ta_usd_kg": round(_pbi_num(nov), 6) if _pbi_num(nov) is not None else None,
                "vaca_4ta_usd_kg": round(_pbi_num(vac), 6) if _pbi_num(vac) is not None else None,
                "vaquillona_4ta_usd_kg": round(_pbi_num(vaq), 6) if _pbi_num(vaq) is not None else None,
                "datasource": "INAC_Uruguay",
                "dataset": "inac",
            }
        )
    if not rows:
        return 0, 0
    _ensure_panel_table(
        conn,
        "inac_rhe_ovinos",
        {
            "year": 0,
            "month": 0,
            "cordero_gancho_usd_kg": 0.0,
            "oveja_gancho_usd_kg": 0.0,
            "novillo_4ta_usd_kg": 0.0,
            "vaca_4ta_usd_kg": 0.0,
            "vaquillona_4ta_usd_kg": 0.0,
            "datasource": "",
            "dataset": "",
        },
    )
    inserted = _insert_rows(conn, "inac_rhe_ovinos", rows)
    logger.info("INAC PBI rhe-ov: %d 候选 → 新插入 %d", len(rows), inserted)
    return len(rows), inserted


async def _fetch_powerbi_cuero(conn: sqlite3.Connection, session: Any) -> tuple[int, int]:
    """Power BI 通道拉取 inac_precios_cuero（新鲜皮革价格 USD/Kg，月度）。"""
    d = {"SourceRef": {"Source": "d"}}
    query = {
        "Version": 2,
        "From": [{"Name": "d", "Entity": "Datos", "Type": 0}],
        "Select": [
            {"Column": {"Expression": d, "Property": "Año"}, "Name": "anio"},
            {"Column": {"Expression": d, "Property": "Mes"}, "Name": "mes"},
            {"Column": {"Expression": d, "Property": "Fecha"}, "Name": "fecha"},
            {"Column": {"Expression": d, "Property": "USD/Kg"}, "Name": "usd_kg"},
        ],
    }
    raw = await _pbi_querydata(session, _PBI_CUERO_REPORT, _PBI_CUERO_MODEL, query, 4, "cuero")
    if not raw:
        return 0, 0
    now = datetime.now()
    cutoff = (now.year, now.month)
    rows = []
    for r in raw:
        anio, mes, fecha, usd = (r + [None] * 4)[:4]
        ym = _pbi_epoch_to_ym(fecha)
        y = _pbi_num(anio)
        mnum = _pbi_month_from_name(mes)
        if ym is None and (y is None or mnum is None):
            continue
        year = ym[0] if ym else int(y)
        month = ym[1] if ym else mnum
        val = _pbi_num(usd)
        if val is None or (year, month) >= cutoff:
            continue
        rows.append(
            {
                "year": year,
                "month": month,
                "usd_kg": round(val, 6),
                "datasource": "INAC_Uruguay",
                "dataset": "inac",
            }
        )
    if not rows:
        return 0, 0
    _ensure_panel_table(
        conn, "inac_precios_cuero", {"year": 0, "month": 0, "usd_kg": 0.0, "datasource": "", "dataset": ""}
    )
    inserted = _insert_rows(conn, "inac_precios_cuero", rows)
    logger.info("INAC PBI cuero: %d 候选 → 新插入 %d", len(rows), inserted)
    return len(rows), inserted


async def _fetch_powerbi_ganado(conn: sqlite3.Connection, session: Any) -> tuple[int, int]:
    """Power BI 通道拉取 inac_exportacion_ganado_en_pie（活畜出口，海关 Aduana，月度按品类）。

    实体 Aduana：5 - Fecha embarque TD(epoch)/6 - Especie/7 - Categoría/
    Sum(1 - Cantidad)/Sum(2 - FOB)/Sum(3 - Peso Neto)。
    Where Especie='BOVINOS' 限定活牛出口主口径；usd_kg 由 fob/peso 推算。
    """
    a = {"SourceRef": {"Source": "a"}}
    query = {
        "Version": 2,
        "From": [{"Name": "a", "Entity": "Aduana", "Type": 0}],
        "Select": [
            {"Column": {"Expression": a, "Property": "5 - Fecha embarque TD"}, "Name": "fecha_emb"},
            {"Column": {"Expression": a, "Property": "6 - Especie"}, "Name": "especie"},
            {"Column": {"Expression": a, "Property": "7 - Categoría"}, "Name": "categoria"},
            {
                "Aggregation": {"Expression": {"Column": {"Expression": a, "Property": "1 - Cantidad"}}, "Function": 0},
                "Name": "cantidad",
            },
            {
                "Aggregation": {"Expression": {"Column": {"Expression": a, "Property": "2 - FOB"}}, "Function": 0},
                "Name": "fob",
            },
            {
                "Aggregation": {
                    "Expression": {"Column": {"Expression": a, "Property": "3 - Peso Neto (volumen)"}},
                    "Function": 0,
                },
                "Name": "peso",
            },
        ],
        "Where": [
            {
                "Condition": {
                    "In": {
                        "Expressions": [{"Column": {"Expression": a, "Property": "6 - Especie"}}],
                        "Values": [[{"Literal": {"Value": "'BOVINOS'"}}]],
                    }
                }
            }
        ],
    }
    raw = await _pbi_querydata(session, _PBI_GANADO_REPORT, _PBI_GANADO_MODEL, query, 6, "ganado")
    if not raw:
        return 0, 0
    now = datetime.now()
    cutoff = (now.year, now.month)
    # (year, month, categoria) → 累加
    agg: dict[tuple[int, int, str], dict[str, float]] = {}
    for r in raw:
        fecha_emb, especie, categoria, cantidad, fob, peso = (r + [None] * 6)[:6]
        ym = _pbi_epoch_to_ym(fecha_emb)
        if ym is None:
            continue  # 层级小计行
        year, month = ym
        if (year, month) >= cutoff:
            continue
        cat = str(categoria).strip() if categoria else "DESCONOCIDO"
        key = (year, month, cat)
        bucket = agg.setdefault(key, {"cantidad": 0.0, "fob": 0.0, "peso": 0.0})
        c = _pbi_num(cantidad) or 0.0
        f = _pbi_num(fob) or 0.0
        p = _pbi_num(peso) or 0.0
        bucket["cantidad"] += c
        bucket["fob"] += f
        bucket["peso"] += p
    if not agg:
        return 0, 0
    rows = []
    for (year, month, cat), v in sorted(agg.items()):
        usd_kg = round(v["fob"] / v["peso"], 6) if v["peso"] else None
        rows.append(
            {
                "year": year,
                "month": month,
                "especie": "BOVINOS",
                "categoria": cat,
                "cantidad": round(v["cantidad"], 4),
                "fob": round(v["fob"], 4),
                "peso_kg": round(v["peso"], 4),
                "usd_kg": usd_kg,
                "datasource": "INAC_Uruguay",
                "dataset": "inac",
            }
        )
    _ensure_panel_table(
        conn,
        "inac_exportacion_ganado_en_pie",
        {
            "year": 0,
            "month": 0,
            "especie": "",
            "categoria": "",
            "cantidad": 0.0,
            "fob": 0.0,
            "peso_kg": 0.0,
            "usd_kg": 0.0,
            "datasource": "",
            "dataset": "",
        },
    )
    inserted = _insert_rows(conn, "inac_exportacion_ganado_en_pie", rows)
    logger.info("INAC PBI ganado: %d 候选 → 新插入 %d", len(rows), inserted)
    return len(rows), inserted


async def _fetch_powerbi_minorista(conn: sqlite3.Connection, session: Any) -> tuple[int, int]:
    """Power BI 通道拉取 inac_precios_minorista（零售肉价 DJUA，月度按品类/币种）。"""
    d = {"SourceRef": {"Source": "d"}}
    query = {
        "Version": 2,
        "From": [{"Name": "d", "Entity": "DJUA Mensual", "Type": 0}],
        "Select": [
            {"Column": {"Expression": d, "Property": "Fecha"}, "Name": "fecha"},
            {"Column": {"Expression": d, "Property": "Categoría"}, "Name": "categoria"},
            {"Column": {"Expression": d, "Property": "Precio promedio"}, "Name": "precio"},
            {"Column": {"Expression": d, "Property": "Moneda"}, "Name": "moneda"},
        ],
    }
    raw = await _pbi_querydata(session, _PBI_MINORISTA_REPORT, _PBI_MINORISTA_MODEL, query, 4, "minorista")
    if not raw:
        return 0, 0
    now = datetime.now()
    cutoff = (now.year, now.month)
    rows = []
    for r in raw:
        fecha, categoria, precio, moneda = (r + [None] * 4)[:4]
        ym = _pbi_epoch_to_ym(fecha)
        if ym is None or not categoria or not moneda:
            continue
        year, month = ym
        if (year, month) >= cutoff:
            continue
        p = _pbi_num(precio)
        if p is None:
            continue
        rows.append(
            {
                "year": year,
                "month": month,
                "categoria": str(categoria).strip(),
                "moneda": str(moneda).strip(),
                "precio": round(p, 6),
                "datasource": "INAC_Uruguay",
                "dataset": "inac",
            }
        )
    if not rows:
        return 0, 0
    _ensure_panel_table(
        conn,
        "inac_precios_minorista",
        {
            "year": 0,
            "month": 0,
            "categoria": "",
            "moneda": "",
            "precio": 0.0,
            "datasource": "",
            "dataset": "",
        },
    )
    inserted = _insert_rows(conn, "inac_precios_minorista", rows)
    logger.info("INAC PBI minorista: %d 候选 → 新插入 %d", len(rows), inserted)
    return len(rows), inserted


async def _fetch_powerbi(conn: sqlite3.Connection) -> tuple[int, int, int]:
    """Power BI 通道总入口：采集已迁出 xlsx 通道的表。

    返回 (inserted, skipped, errors)。单表失败不中断整体。
    采集红线：纯增量 upsert（INSERT OR IGNORE），绝不清表。
    """

    inserted = 0
    skipped = 0
    errors = 0

    try:
        async with guarded_session(headers={"User-Agent": UA}, trust_env=False) as session:
            for label, coro_factory in (
                ("PRECIOS_PBI", _fetch_powerbi_precios),
                ("EXPO_P1_PBI", _fetch_powerbi_expo_destino),
                ("EXPO_MERCADOS_PBI", _fetch_powerbi_expo_mercados),
                ("FAENA_SEMANAL_PBI", _fetch_powerbi_weekly_slaughter),
                ("EQUINOS_PBI", _fetch_powerbi_equinos),
                ("RHE_BOV_PBI", _fetch_powerbi_rhe_bovinos),
                ("RHE_OV_PBI", _fetch_powerbi_rhe_ovinos),
                ("CUERO_PBI", _fetch_powerbi_cuero),
                ("GANADO_PBI", _fetch_powerbi_ganado),
                ("MINORISTA_PBI", _fetch_powerbi_minorista),
            ):
                try:
                    candidate, count = await coro_factory(conn, session)
                    if candidate == 0:
                        # 上游真没返回可用行 → 记为 skipped（如实反映缺口）
                        logger.warning("INAC %s: 上游返回 0 候选行", label)
                        skipped += 1
                    elif count == 0:
                        # 有候选但全部已存在 → 数据已最新，属正常，不计失败
                        logger.info("INAC %s: %d 候选行全部已存在（数据已最新）", label, candidate)
                    else:
                        inserted += count
                    conn.execute(
                        "INSERT OR REPLACE INTO fetch_state "
                        "(source, dataset, slice_key, completed, row_count, updated_at, last_data_date) "
                        "VALUES (?, ?, ?, 0, ?, datetime('now'), NULL)",
                        (SOURCE, label, "latest", count),
                    )
                    conn.commit()
                except Exception as exc:
                    logger.error("INAC %s: %s", label, exc)
                    errors += 1
                await asyncio.sleep(0.5)
    except Exception as exc:
        logger.error("INAC powerbi fetch: %s", exc)
        errors += 1

    return inserted, skipped, errors


# ── INE 官方 IPC（独立于 INAC 的新数据源，2026-08-30 新增）──
# INAC 的 Power BI 实体 preciospbi 停更于 2024-12（已实拉上游确认，非适配 bug），
# 而乌拉圭官方消费物价指数由 INE（Instituto Nacional de Estadística）持续发布。
# 此处接官方 xlsx 直链，补齐 2025 起的通胀序列。
#
# 官方直链（Base Octubre 2022=100，月频，滞后约 1 个月）：
#   https://www5.ine.gub.uy/documents/Estadísticaseconómicas/SERIES Y OTROS/IPC/
#       Base Octubre 2022=100/IPC gral y variaciones_base 2022.xlsx
#
# 口径：INE 官方 IPC，基期 Base Octubre 2022=100（2024-12≈114.32）。
# 乌拉圭 CPI 唯一权威来源（INAC 转载序列 preciospbi 已于 2024-12 停更并退役）。
_INE_IPC_URL = (
    "https://www5.ine.gub.uy/documents/Estad%C3%ADsticasecon%C3%B3micas/"
    "SERIES%20Y%20OTROS/IPC/Base%20Octubre%202022=100/"
    "IPC%20gral%20y%20variaciones_base%202022.xlsx"
)
# 仅取 2016 年起（与 INE 报表历史起点一致）；更早值会摧毁图表纵轴，不入。
# 1937 起的早期值（1937-07≈1.59e-07）会摧毁前端图表纵轴刻度，故不入库。
_INE_IPC_START_YEAR = 2016


def _ensure_ine_ipc_table(conn: sqlite3.Connection) -> None:
    """建 ine_ipc 表：业务键 UNIQUE(year, month)，保证重复抓取幂等。

    与 inac_precios 同款（业务键 UNIQUE 而非 row_hash）——即便 INE 后续修订某月数值，
    INSERT OR IGNORE 也不会产生重复行。
    """
    conn.execute("""
        CREATE TABLE IF NOT EXISTS ine_ipc (
            year INTEGER NOT NULL,
            month INTEGER NOT NULL,
            indice REAL,
            var_mensual REAL,
            var_12m REAL,
            datasource TEXT,
            dataset TEXT,
            UNIQUE(year, month)
        )
    """)
    conn.commit()


def _parse_ine_ipc_xlsx(data: bytes) -> list[dict[str, Any]]:
    """解析 INE IPC xlsx → 月度行（纯 CPU，供 asyncio.to_thread 调用，勿传 conn）。

    工作表 'IPC_Cua 2.0'：前 8 行为标题/表头，数据自第 9 行起。
    A=Mes y año(datetime) B=Número Índice C=Variación mensual%
    D=Acum. año% E=Acum. 12 meses% F=Trimestre G=Cuatrimestre H=Semestre。
    """
    import datetime as _dt

    import openpyxl

    wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
    ws = wb["IPC_Cua 2.0"]
    rows: list[dict[str, Any]] = []
    for row in ws.iter_rows(min_row=9, values_only=True):
        d = row[0]
        if not isinstance(d, _dt.datetime) or d.year < _INE_IPC_START_YEAR:
            continue
        idx, mensual, acum12 = row[1], row[2], row[4]
        if idx is None:
            continue
        rows.append(
            {
                "year": d.year,
                "month": d.month,
                "indice": round(float(idx), 6),
                "var_mensual": round(float(mensual), 6) if mensual is not None else None,
                "var_12m": round(float(acum12), 6) if acum12 is not None else None,
                "datasource": "INE_Uruguay",
                "dataset": "ine_ipc",
            }
        )
    return rows


async def _fetch_ine_ipc(conn: sqlite3.Connection) -> tuple[int, int, int]:
    """拉取 INE 官方 IPC 月度序列写入 ine_ipc 表。

    返回 (inserted, skipped, errors)。调用方判定成功须看 inserted+skipped，
    不能只判 errors==0 —— 「有候选但 0 新增」通常是数据已最新，而
    「0 候选」才是上游缺口，两者都不能笼统记成成功（本项目既有判定缺陷）。

    采集红线：纯增量 upsert（INSERT OR IGNORE），绝不清表。
    """
    import aiohttp

    try:
        async with guarded_session(headers={"User-Agent": UA}, trust_env=False) as session:
            async with session.get(_INE_IPC_URL, timeout=aiohttp.ClientTimeout(total=120)) as resp:
                if resp.status != 200:
                    logger.warning("INE IPC: HTTP %d", resp.status)
                    return 0, 0, 1
                data = await resp.read()
    except Exception as exc:
        logger.warning("INE IPC: 下载失败: %s", exc)
        return 0, 0, 1

    # 解析是 CPU 密集且可能抛异常；conn 绝不能进线程（sqlite 主线程连接会报
    # ProgrammingError），故线程内只做 bytes → list[dict] 的纯计算。
    try:
        rows = await asyncio.to_thread(_parse_ine_ipc_xlsx, data)
    except Exception as exc:
        logger.warning("INE IPC: 解析失败: %s", exc)
        return 0, 0, 1
    if not rows:
        logger.warning("INE IPC: 解析到 0 行，拒绝落库（防静默丢数据）")
        return 0, 0, 1

    # 当月不写：INE 在次月初才发布当月数据，提前写入会拿到不完整/占位值。
    now = datetime.now()
    cutoff = (now.year, now.month)
    rows = [r for r in rows if (r["year"], r["month"]) < cutoff]
    if not rows:
        logger.warning("INE IPC: 过滤当月后无可用行")
        return 0, 0, 1

    _ensure_ine_ipc_table(conn)
    inserted = _insert_rows(conn, "ine_ipc", rows)
    skipped = len(rows) - inserted
    logger.info("INE IPC: %d 候选 → 新插入 %d，已存在 %d", len(rows), inserted, skipped)
    return inserted, skipped, 0


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# INAC 年度分部门屠宰（serie-anual-faena-bovinos，1991→今，file/1277）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 上游 xlsx（仍活跃，沙箱联网被拦，下载步骤做成可注入函数便于单测）：
#   https://www.inac.uy/innovaportal/file/1277/1/
#       serie-anual-faena-bovinos-edad-y-departamento-origen-ganado-desde-1991_c1277.xls
#
# 按 year 分段 upsert 到 3 张既有年度表（与 COLUMN_MAPPINGS 一致）：
#   year<=2000 → inac_annual_slaughter_faenaxdpto_1991_al_2000
#   year==2001 → inac_annual_slaughter_faenaxdpto_2001
#   year>=2002 → inac_annual_slaughter_faenaxdpto_2002_en_adelante
#
# 每行带 row_hash（与 _insert_rows 幂等一致）+ datasource='INAC_Uruguay' + dataset。
#
# ⚠️ inac_annual_slaughter_tabla_din_mica_1（透视表）已于 2026-09-08 删除：
#   该表为前端 u12 在用的透视快照，数据 100% 被 3 张年度明细表覆盖，
#   故删表并清理引用；前端 u12 现直读明细表（extractSlaughterByDeptPivot）。

# 上游 xlsx 直链
_ANNUAL_FAENA_XLSX_URL = (
    "https://www.inac.uy/innovaportal/file/1277/1/"
    "serie-anual-faena-bovinos-edad-y-departamento-origen-ganado-desde-1991_c1277.xls"
)

# year 分段 → 目标表：(year 下界, year 上界, 表名)；上界 9999 兜底覆盖未来年份。
_ANNUAL_FAENA_TABLES: list[tuple[int, int, str]] = [
    (0, 2000, "inac_annual_slaughter_faenaxdpto_1991_al_2000"),
    (2001, 2001, "inac_annual_slaughter_faenaxdpto_2001"),
    (2002, 9999, "inac_annual_slaughter_faenaxdpto_2002_en_adelante"),
]


# UA 头轮换池：INAC/file 直链偶发 WAF/瞬时 4xx，重试时轮换 UA 提升命中率
# （如 evolucion-semanal-de-faena.xlsx 于 2026-08-30 曾误报 404，2026-09-08 复核 HTTP 200 仍在线）
_UA_POOL: tuple[str, ...] = (
    "Mozilla/5.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
)


async def _http_get_retry(session: Any, url: str, *, n_retry: int = 2, timeout: float = 120) -> bytes:
    """aiohttp GET 带重试 + UA 头轮换的辅助函数（供 INAC 直链下载复用）。

    直链（年度/周度 xlsx）偶发瞬时 WAF 拦截或 4xx，单次误判会漏抓/误删；
    故每次重试轮换 UA 头以提升命中率，全部重试失败才抛 RuntimeError。
    调用方负责 session 的创建与生命周期管理。

    Args:
        session: 已存在的 aiohttp.ClientSession
        url: 目标 URL
        n_retry: 重试次数（首次 + 额外重试），默认 2
        timeout: 单次请求超时（秒），默认 120

    Returns:
        响应体 bytes

    Raises:
        RuntimeError: 所有重试均非 200 或网络异常
    """
    import aiohttp

    last_err: Exception | None = None
    for attempt in range(max(1, n_retry)):
        ua = _UA_POOL[attempt % len(_UA_POOL)]
        try:
            async with session.get(
                url,
                headers={"User-Agent": ua},
                timeout=aiohttp.ClientTimeout(total=timeout),
            ) as resp:
                if resp.status != 200:
                    last_err = RuntimeError(f"{url} HTTP {resp.status} (attempt {attempt + 1})")
                    continue
                return await resp.read()
        except Exception as exc:  # 网络异常同样重试
            last_err = exc
    raise RuntimeError(f"http GET failed after {n_retry} attempts: {url}: {last_err}")


async def _download_annual_faena_xlsx() -> bytes:
    """下载上游年度分部门屠宰 xlsx（1991→今，INAC file/1277）。

    沙箱联网被拦，真实运行需在可联网环境执行；单测通过 monkeypatch
    _load_annual_faena_rows 绕过本下载步骤。直链偶发瞬时 4xx/WAF 误判，
    改用 _http_get_retry（UA 轮换+重试）兜底，避免单次误判 404（见 file/11998 复核）。
    """

    async with guarded_session(headers={"User-Agent": UA}, trust_env=False) as session:
        return await _http_get_retry(session, _ANNUAL_FAENA_XLSX_URL, n_retry=2)


def _parse_annual_faena_xlsx(data: bytes) -> list[dict[str, Any]]:
    """解析 INAC 年度分部门屠宰表 → 行列表（year/department/category/dentition/head_count）。

    上游 file/1277 实为 .xls（OLE2）文件，openpyxl 仅支持 .xlsx 会抛 BadZipFile；
    故按文件魔数自动判定引擎：OLE2 魔数 d0cf11e0a1b11ae1 → xlrd（.xls），否则 → openpyxl（.xlsx）。
    两种引擎统一转换为「sheet → 行(元组)」后走同一套西语表头定位/抽取逻辑，
    与 COLUMN_MAPPINGS 的 (year, department, category, dentition, head_count) 一一对应。

    表头含 'Año'/'Depto'/'Categoria'/'Denticion'/'Cabezas'（西语、可能带重音），
    按表头动态定位列位（兼容重音/大小写），逐行抽取数据行；
    非数字年份（标题/合计/空行）自动跳过。year 归整为 int、head_count 归整为 float。
    """
    import io
    import unicodedata

    # 西语表头（去重音、小写）→ 目标列 key
    # 注：'Año' 经 NFD 去重音 → 'ano'（a-ñ-o），故 year 须含 'ano' 才能命中带 ñ 的表头
    EXPECTED = {
        "año": "year",
        "anio": "year",
        "ano": "year",
        "depto": "department",
        "departamento": "department",
        "categoria": "category",
        "categoría": "category",
        "denticion": "dentition",
        "dentición": "dentition",
        "cabezas": "head_count",
        "cabezas faenadas": "head_count",
    }

    def _norm(value: Any) -> str:
        if value is None:
            return ""
        s = str(value).strip().lower()
        return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.combining(c) == 0)

    # 1) 按魔数选引擎，统一为 sheets_rows: list[list[tuple]]
    is_xls = data[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
    sheets_rows: list[list[tuple[Any, ...]]] = []
    if is_xls:
        import xlrd

        book = xlrd.open_workbook(file_contents=data)
        for sh in book.sheets():
            sheets_rows.append([tuple(sh.cell_value(r, c) for c in range(sh.ncols)) for r in range(sh.nrows)])
    else:
        import openpyxl

        wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
        for ws in wb.worksheets:
            sheets_rows.append([tuple(row) for row in ws.iter_rows(values_only=True)])

    # 2) 通用解析核心（与原逻辑一致，遍历 sheets_rows）
    rows: list[dict[str, Any]] = []
    for sheet in sheets_rows:
        # 2a) 定位表头行：出现 año + cabezas 两列即判定为表头
        header_idx = -1
        col_map: dict[str, int] = {}
        for i, row in enumerate(sheet):
            found: dict[str, int] = {}
            for j, cell in enumerate(row):
                if cell is None:
                    continue
                key = EXPECTED.get(_norm(cell))
                if key:
                    found[key] = j
            if "year" in found and "head_count" in found:
                header_idx = i
                col_map = found
                break
        if header_idx < 0:
            continue

        # 2b) 抽取数据行
        for row in sheet[header_idx + 1 :]:
            if not row or all(c is None for c in row):
                continue
            yc = col_map.get("year")
            hc = col_map.get("head_count")
            if yc is None or hc is None or yc >= len(row) or hc >= len(row):
                continue
            raw_year = row[yc]
            try:
                year = int(float(raw_year))  # type: ignore[arg-type]
            except (TypeError, ValueError):
                continue  # 标题/合计/非数字行
            if year <= 0:
                continue
            head = _num(row[hc])
            if head is None:
                head = 0.0
            dept = (
                str(row[col_map["department"]]).strip()
                if "department" in col_map
                and col_map["department"] < len(row)
                and row[col_map["department"]] is not None
                else ""
            )
            cat = (
                str(row[col_map["category"]]).strip()
                if "category" in col_map and col_map["category"] < len(row) and row[col_map["category"]] is not None
                else ""
            )
            dent = (
                str(row[col_map["dentition"]]).strip()
                if "dentition" in col_map and col_map["dentition"] < len(row) and row[col_map["dentition"]] is not None
                else ""
            )
            if not dept and not cat:
                continue  # 无部门无类别的空数据行
            rows.append(
                {
                    "year": year,
                    "department": dept,
                    "category": cat,
                    "dentition": dent,
                    "head_count": head,
                }
            )
    return rows


async def _load_annual_faena_rows() -> list[dict[str, Any]]:
    """下载并解析上游年度表 → 全量年度行。

    真实路径：aiohttp 下载 _ANNUAL_FAENA_XLSX_URL → _parse_annual_faena_xlsx
    （按文件魔数自动选 xlrd 解析 .xls / openpyxl 解析 .xlsx）。
    单测可整体 monkeypatch 本函数为返回 fixture 行的协程，避免联网。
    """
    data = await _download_annual_faena_xlsx()
    return _parse_annual_faena_xlsx(data)


def _backfill_annual_row_hash(conn: sqlite3.Connection, table: str) -> None:
    """为既有历史快照行补全 row_hash，使首跑幂等（不与解析出的同值行重复）。

    3 张年度表的历史快照由早期手工导入、无 row_hash；首次运行 _fetch_annual_faena_xlsx
    前为其补 row_hash（与 _insert_rows 同口径：year int / head_count float / 其余 TEXT），
    则解析出的同值行命中 UNIQUE(row_hash) → INSERT OR IGNORE 跳过，不产生重复行。
    标题/元数据行（year 非数字）保留 NULL（不与解析数据冲突）。
    """
    import hashlib

    safe = _safe_table_name(table)
    existing = conn.execute(
        f"SELECT id, year, department, category, dentition, head_count, datasource, dataset "
        f'FROM "{safe}" WHERE row_hash IS NULL'
    ).fetchall()
    if not existing:
        return
    for rid, year, dept, cat, dent, head, ds, dataset in existing:
        try:
            y = int(float(year))  # type: ignore[arg-type]
        except (TypeError, ValueError):
            continue  # 标题/元数据行：保留 NULL
        try:
            h = float(head) if head not in (None, "") else 0.0  # type: ignore[arg-type]
        except (TypeError, ValueError):
            h = 0.0
        payload = {
            "year": y,
            "department": dept or "",
            "category": cat or "",
            "dentition": dent or "",
            "head_count": h,
            "datasource": ds or "INAC_Uruguay",
            "dataset": dataset or "inac",
        }
        rh = hashlib.md5(str(sorted(payload.items())).encode("utf-8")).hexdigest()
        conn.execute(f'UPDATE "{safe}" SET row_hash=? WHERE id=?', (rh, rid))
    conn.commit()


async def _fetch_annual_faena_xlsx(conn: sqlite3.Connection) -> tuple[int, int, int]:
    """重接 INAC 年度分部门屠宰（1991→今）采集，按 year 分段 upsert 到 3 张年度表。

    返回 (inserted, skipped, errors)。单表异常不计中断整体。

    - 此前代码层无抓取逻辑（3 张年度表长期未更新），现重接 fetcher。
    - 分段：year<=2000 → _1991_al_2000；year==2001 → _2001；year>=2002 → _2002_en_adelante。
    - 每行带 row_hash（与 _insert_rows 幂等一致）+ datasource='INAC_Uruguay' + dataset。
    - inac_annual_slaughter_tabla_din_mica_1 透视表已于 2026-09-08 删除（被 3 张年度明细表取代），见上文。
    - 幂等：运行前为既有历史行补 row_hash（_backfill_annual_row_hash），使重跑不产生重复行。
    """
    try:
        rows = await _load_annual_faena_rows()
    except Exception as exc:
        logger.error("INAC annual faena: download/parse failed: %s", exc)
        return 0, 0, 1
    if not rows:
        logger.warning("INAC annual faena: 0 rows parsed, skipping")
        return 0, 0, 1

    # 按 year 分段到 3 张表
    buckets: dict[str, list[dict[str, Any]]] = {t[2]: [] for t in _ANNUAL_FAENA_TABLES}
    for r in rows:
        y = int(r.get("year") or 0)
        target = None
        for lo, hi, table in _ANNUAL_FAENA_TABLES:
            if lo <= y <= hi:
                target = table
                break
        if target is not None:
            buckets[target].append(r)

    inserted = 0
    skipped = 0
    errors = 0
    for _lo, _hi, table in _ANNUAL_FAENA_TABLES:
        table_rows = buckets[table]
        if not table_rows:
            continue
        try:
            # 确保表存在且带 row_hash + 唯一索引（幂等基础）
            _ensure_panel_table(conn, table, dict(table_rows[0]))
            # 既有历史行补 row_hash → 首跑幂等（避免与解析同值行重复）
            _backfill_annual_row_hash(conn, table)
            # 补齐元数据列（深拷贝，避免 _insert_rows 就地写 row_hash 污染源 fixture）
            out_rows: list[dict[str, Any]] = []
            for r in table_rows:
                rr = dict(r)
                rr["datasource"] = "INAC_Uruguay"
                rr["dataset"] = "inac"
                out_rows.append(rr)
            count = _insert_rows(conn, table, out_rows, replace=False)
            inserted += count
            skipped += len(out_rows) - count
            conn.execute(
                "INSERT OR REPLACE INTO fetch_state "
                "(source, dataset, slice_key, completed, row_count, updated_at, last_data_date) "
                "VALUES (?, ?, ?, 0, ?, datetime('now'), NULL)",
                (SOURCE, "annual_faena", table, count),
            )
            conn.commit()
            logger.info(
                "INAC annual faena %s: %d 行 → 新插入 %d（已存在 %d）",
                table,
                len(out_rows),
                count,
                skipped,
            )
        except Exception as exc:
            logger.error("INAC annual faena %s: %s", table, exc)
            errors += 1

    return inserted, skipped, errors


def _merge_faena_p1_rows(rows_by_cat: dict[str, list[dict[str, Any]]], year: int) -> list[dict[str, Any]]:
    """FAENA_P1：把各品类解析行（{year, month, categoria, cabezas, cabezas_py}）合并为月度行。

    inac_faena_bovinos_mensual 表形态：一行/月，列为 novillos/vacas/terneros/toros/total(+_py)。
    total = novillos+vacas+terneros+toros（当年）；total_py 同上一年。

    审计 #25：缺失品类不再用 `or 0` 补齐 —— 缺失就是缺失，置 None 并记 warning 日志；
    禁止隐式 0 补齐掩盖真实缺失（会造成前端把缺失当 0 展示）。
    """
    _CATEGORY_KEYS = ("novillos", "vacas", "terneros", "toros")

    by_month: dict[int, dict[str, Any]] = {}
    for cat, rows in rows_by_cat.items():
        key = cat.lower()
        for r in rows:
            m = r["month"]
            rec = by_month.setdefault(m, {"year": year, "month": m})
            rec[key] = r.get("cabezas")
            rec[key + "_py"] = r.get("cabezas_py")
    out: list[dict[str, Any]] = []
    for m in sorted(by_month):
        rec = by_month[m]
        # 缺失品类 → None（不补 0）；当年/上年各自统计缺失并告警
        missing = [k for k in _CATEGORY_KEYS if rec.get(k) is None]
        if missing:
            logger.warning(
                "INAC FAENA_P1 %d-%02d: missing categories %s (kept NULL, total may be understated)",
                year,
                m,
                missing,
            )
        missing_py = [k for k in _CATEGORY_KEYS if rec.get(k + "_py") is None]
        if missing_py:
            logger.warning(
                "INAC FAENA_P1 %d-%02d: missing prior-year categories %s (kept NULL)",
                year,
                m,
                missing_py,
            )
        nov, vac, ter, tor = (rec.get(k) for k in _CATEGORY_KEYS)
        nov_py, vac_py, ter_py, tor_py = (rec.get(k + "_py") for k in _CATEGORY_KEYS)
        out.append(
            {
                **_PANEL_META_FAENA,
                "year": year,
                "month": m,
                "novillos": nov,
                "vacas": vac,
                "terneros": ter,
                "toros": tor,
                "total": _sum_not_none(nov, vac, ter, tor),
                "novillos_py": nov_py,
                "vacas_py": vac_py,
                "terneros_py": ter_py,
                "toros_py": tor_py,
                "total_py": _sum_not_none(nov_py, vac_py, ter_py, tor_py),
            }
        )
    return out


def _sum_not_none(*values: Any) -> float | None:
    """对非 None 数值求和；全部为 None 时返回 None（避免把缺失品类当 0 求和）。"""
    present = [v for v in values if v is not None]
    if not present:
        return None
    return sum(present)


async def _fetch_faena_p1_merged(
    conn: sqlite3.Connection, session: Any, cfg: dict, year: int, month: int
) -> list[dict[str, Any]]:
    """FAENA_P1：faena-especie 按 categoria（Novillos/Vacas/Terneros/Toros）查询并合并为月度行。"""
    cats = cfg.get("categories") or ["Novillos", "Vacas", "Terneros", "Toros"]
    rows_by_cat: dict[str, list[dict[str, Any]]] = {}
    for cat in cats:
        cat_cfg = {
            **cfg,
            "query_params": {**cfg["query_params"], "categoria": cat},
            "entity": cat,
        }
        body, _source_file = await _panel_download(session, cat_cfg, year, month)
        if not body:
            logger.warning("INAC FAENA_P1: categoria=%s download failed", cat)
            continue
        cat_rows = _parse_panel_xlsx(
            body,
            cfg["parser"],
            {"year": year, "month": month, "entity": cat, "entity_col": cfg.get("entity_col", "")},
        )
        rows_by_cat[cat] = cat_rows
    return _merge_faena_p1_rows(rows_by_cat, year)
