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
import re
import sqlite3
import tempfile
from pathlib import Path
from typing import Any

import aiohttp
import pandas as pd

from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
)
from backend.src.apps.crawler.infrastructure.db.connection_factory import connect

logger = logging.getLogger(__name__)

SOURCE = "argentina_magyp"


def _safe_identifier(name: Any, *, fallback: str = "col") -> str:
    """净化 SQL 标识符（列名/表名）：剔除注入字符 + 白名单校验，非法回退 fallback。

    与 base_collector._safe_identifier 等价实现（审计 #21）：_insert_rows 动态拼列名
    前必须白名单校验，禁止把未清洗的上游键名直接拼进 INSERT。
    """
    cleaned = str(name).replace('"', "").replace(";", "").replace("'", "").replace("`", "")
    cleaned = cleaned.strip()
    if not cleaned:
        return fallback
    if cleaned[0].isalpha() or cleaned[0] == "_":
        if all(c.isalnum() or c == "_" for c in cleaned):
            return cleaned
    return fallback

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 4 个 MAGyP Excel 数据源配置（URL 已更新至 MAGyP 最新路径）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

DATA_SOURCES = [
    {
        "key": "industry_indicators",
        "table": "magyp_industry_indicators",
        "url": "https://www.magyp.gob.ar/sitio/areas/ss_ganaderia/archivos/Planilla_indicadores_bovinos_desde_1990_MENSUAL.xlsx",
        "cn_name": "MAGyP 牛只月度指标仪表盘 (活跃, 1990-2026)",
    },
    {
        "key": "cattle_slaughter",
        "table": "magyp_cattle_slaughter",
        "url": "",
        "skip_auto_fetch": True,
        "cn_name": "MAGyP 屠宰数据 (已废弃: 独立 Excel 已 404，数据来自 industry_indicators 同源)",
    },
    {
        "key": "cattle_price",
        "table": "magyp_cattle_price",
        "url": "",
        "skip_auto_fetch": True,
        "cn_name": "MAGyP 价格数据 (已废弃: 独立 Excel 已 404，数据来自 industry_indicators 同源)",
    },
    {
        "key": "monthly_summary",
        "table": "magyp_monthly_summary",
        "url": "",
        "skip_auto_fetch": True,
        "cn_name": "MAGyP 月度摘要/IGMAG指数 (已废弃: 独立 Excel 已 404，数据来自 industry_indicators 同源)",
    },
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 数据治理不变式 (ADR-002) — MAGyP 跨国对比表冻结规则
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 以下两张表 (mercosur_price / international_price) 按 ADR-002 数据治理决策冻结：
    #   1. MAGyP 命名空间只承载阿根廷官方数据，禁止注入 CEPEA/USDA/StatsCan/MLA/FRED
    #      等任何第三方源。曾用第三方源拼凑的 2026 增量行已删除并清理。
    #   2. 表中 Brasil-SP / EE.UU / Canadá / Australia 等列是 MAGyP 官方发布的
    #      对比数据（来自原始 MAGyP 对比 Excel），并非从第三方源抓取，合规。
    #   3. 粒度为月度 (period='YYYY-MM')，覆盖 2015-01~2025-12，共 132 行/表，
    #      非年度数据。冻结后不再追加任何新月份。
    #   4. 任何向这两张表写入第三方源或续更 2026+ 月份都违反数据归属原则，必须拒绝。
    #      update_comparison_tables() 已改为 no-op 强制落地此不变式。
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    {
        "key": "mercosur_price",
        "table": "magyp_mercosur_price",
        "url": "",
        "skip_auto_fetch": True,
        "cn_name": (
            "MAGyP 南共市活牛价格对比。原始 Excel 已 404 停发；按 ADR-002 数据治理决策，"
            "MAGyP 命名空间只承载阿根廷官方数据，禁止混入 CEPEA/USDA/StatsCan/MLA 等第三方源。"
            "本表已冻结于官方最后版本 2025-12（132 行），2015–2025 历史数据保留，停止更新即停止。"
        ),
    },
    {
        "key": "international_price",
        "table": "magyp_international_price",
        "url": "",
        "skip_auto_fetch": True,
        "cn_name": (
            "MAGyP 国际活牛价格对比。原始 Excel 已 404 停发；按 ADR-002 决策不再跨源拼凑续更"
            "（曾用 USDA/StatsCan/MLA 注入 2026 数据，已撤销并清理）。本表冻结于官方最后版本 "
            "2025-12（132 行），停止更新即停止，不引入第三方源。"
        ),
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

    # 确保元数据表（7 列，与 argentina_mag.py 保持一致）
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT, last_data_date TEXT DEFAULT '',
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
                    try:
                        rows = _parse_excel(tmp_path, key)
                    finally:
                        Path(tmp_path).unlink(missing_ok=True)  # 清理临时文件

                    if not rows:
                        logger.warning("MAGyP %s: no data rows parsed (source may not have updated yet)", key)
                        # 不标记 completed=1：空数据可能是源未更新或临时故障，下次增量应重试
                        conn.execute(
                            "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,0,0,datetime('now'),'')",
                            (SOURCE, key, "latest"),
                        )
                        continue

                    # 确保表存在
                    _ensure_table_dynamic(conn, table_name, rows[0])

                    # 幂等护栏：无 UNIQUE 约束时 INSERT OR IGNORE 不去重
                    # （2026-08-28 MLA 事故教训）。行业指标表按月唯一即可幂等；
                    # 存量表已有重复行时建索引会失败 → 记 warning 人工去重，不阻断本轮。
                    if table_name == "magyp_industry_indicators":
                        try:
                            conn.execute(
                                "CREATE UNIQUE INDEX IF NOT EXISTS uq_magyp_industry_ym "
                                "ON magyp_industry_indicators(year, month)"
                            )
                        except sqlite3.IntegrityError as _idx_exc:
                            logger.warning(
                                "MAGyP %s: 存在重复 (year,month) 行，跳过唯一索引：%s",
                                key,
                                _idx_exc,
                            )

                    # 写入数据
                    success, errors = _insert_rows(conn, table_name, rows)
                    conn.execute(
                        "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,?,datetime('now'),'')",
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
        try:
            _last = get_last_date(conn, "magyp_industry_indicators", "year")
            record_fetch_meta(conn, "argentina_magyp", last_date=str(_last) if _last else None, row_count=total_inserted)
        except Exception as _e:
            logger.warning(
                "Swallowed exception (non-fatal, observability added): %s",
                _e, exc_info=True,
            )
        conn.close()

    logger.info("MAGyP fetch complete: inserted=%d, errors=%d", total_inserted, total_errors)
    return {"inserted": total_inserted, "skipped": 0, "errors": total_errors}


async def update_comparison_tables(source_db_path: str) -> dict:
    """MAGyP 跨国对比价格表（magyp_mercosur_price / magyp_international_price）。

    数据治理决策（ADR-002）：MAGyP 命名空间只承载阿根廷官方数据，
    禁止注入 USDA / StatsCan / MLA / CEPEA / FRED 等第三方源。
    原始 MAGyP 对比 Excel 已 404 停发，故这两张表在最后官方版本（2025-12）冻结，
    不再续更、不再跨源拼凑。

    本函数保留签名以兼容 ArgentinaCollector._fetch_external() 调用，为空操作，
    并附带冻结守卫（2026-08-24 新增）：每次调用校验两表状态（行数=132 且
    MAX(period)='2025-12'），越界即返回 error，绝不续写。

    Args:
        source_db_path: 源 DB 路径（cattle_argentina.db）

    Returns:
        {"frozen": True, "tables": [...], "reason": "..."}
        或 {"error": "..."}（冻结守卫发现越界时）
    """
    # ── 冻结守卫：任何续写路径先验状态，越界则拒绝 ──────────────
    import sqlite3 as _sqlite3

    frozen_tables = {
        "magyp_mercosur_price": 132,
        "magyp_international_price": 132,
    }
    guard_errors: list[str] = []
    try:
        conn = _sqlite3.connect(source_db_path)
        for tbl, expect_rows in frozen_tables.items():
            try:
                cnt, max_period = conn.execute(
                    f"SELECT COUNT(*), MAX(period) FROM {tbl!r}"
                ).fetchone()
            except _sqlite3.OperationalError:
                cnt, max_period = None, None
            if cnt != expect_rows or max_period != "2025-12":
                guard_errors.append(
                    f"{tbl}: rows={cnt} (期望 {expect_rows}), MAX(period)={max_period} (期望 2025-12)"
                )
        conn.close()
    except Exception as exc:  # 连接失败不阻塞主流程，仅告警
        logger.warning("update_comparison_tables: 冻结守卫检查异常: %s", exc)

    if guard_errors:
        msg = "MAGyP 冻结表被越界写入，违反 ADR-002： " + " | ".join(guard_errors)
        logger.error(msg)
        return {"frozen": False, "error": msg, "tables": list(frozen_tables)}

    logger.info(
        "update_comparison_tables: MAGyP 对比表冻结状态校验通过（132 行/表，MAX=2025-12），跳过续更"
    )
    return {
        "frozen": True,
        "tables": ["magyp_mercosur_price", "magyp_international_price"],
        "reason": "MAGyP 对比表官方源已停发，按数据治理决策冻结，禁止跨源拼凑",
    }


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

    # ── 列名 = 契约列名（位置映射）────────────────────────────────────────────
    # 2026-08-29 修复：上游文件表头自某次改版起拆成两行（分组行 + 子项行），
    # 而下游契约（live 表列名 / data_cleaner._ARG_MAGYP_COLUMN_MAP / 前端序列名）
    # 是合并后的完整名（如 "TRANSFORMACIÓN / Faena Total País (Cabezas)"）。
    # 旧 _clean_col_name 把子项行清洗成下划线名 → 与契约全错位 →
    # 再叠加行键缺 year/month，_insert_rows 把整份文件 440 行全部拒掉 →
    # crawl_log 每波恒定 "440 rows error"，magyp_industry_indicators 自 2026-05 冻结。
    # 现改为按"文件列位置 → 契约列名"显式映射（列序/列数与契约同源硬编码，
    # 若上游增删列 → 数量断言失败会大声报错，不再静默漂移）。
    # 注意：dropna(axis=1) 已剔除全空的第 0 列，剩余列对应文件位置 1..16，
    # 故用 i+1 对齐 _MAGYP_CONTRACT_COLUMNS。
    data.columns = [
        _MAGYP_CONTRACT_COLUMNS.get(i + 1, f"col_{i + 1}")
        for i in range(len(data.columns))
    ]
    if len(data.columns) != len(_MAGYP_CONTRACT_COLUMNS) or any(
        str(c).startswith("col_") for c in data.columns
    ):
        logger.warning(
            "MAGyP %s: 表头列数/列名与契约不符（实际 %d 列）——上游改版需更新 "
            "_MAGYP_CONTRACT_COLUMNS。前 5 列: %s",
            source_key,
            len(data.columns),
            [str(c) for c in data.columns[:5]],
        )
        return []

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
            rows.append(r)

    # ── 规范化时间列 → year/month/period ────────────────────────────────────
    # 2026-08-29 修复（第二处）：行键从不含 year/month，_insert_rows 的必填校验
    # REQUIRED_FIELDS={"year","month"} 会把整份文件全拒 → 恒 440 errors。
    for r in rows:
        tv = next((r[tc] for tc in time_cols if tc in r and not str(tc).startswith("_")), None)
        ym = _normalize_time_value(tv) if tv is not None else None
        if ym and ym[1]:
            r["year"] = int(ym[0])
            r["month"] = int(ym[1])
            r["period"] = f"{int(ym[0]):04d}-{int(ym[1]):02d}"

    return rows


# ── MAGyP 行业指标表：文件列位置 → 契约列名 ──────────────────────────────────
# 与 data_cleaner._ARG_MAGYP_COLUMN_MAP / live 表列名同源（2026-08 实测上游文件）。
# 位置即契约：上游若改版（增/删/换列），_parse_excel 的数量断言会失败并大声报错。
_MAGYP_CONTRACT_COLUMNS: dict[int, str] = {
    1: "Mes/Año",
    2: "TRANSFORMACIÓN / Faena Total País (Cabezas)",
    3: "TRANSFORMACIÓN / % Hembras",
    4: "TRANSFORMACIÓN / Producción    (en miles de toneladas res con hueso)",
    5: "TRANSFORMACIÓN / Peso promedio Res",
    6: "TERNERO 160-180 / Precio (KgVivo en Pesos)",
    7: "LIVIANO HASTA 390 Kg Vivo / Precio (KgVivo en Pesos)",
    8: "NOVILLOS / Precio (KgVivo en Pesos)",
    9: "NOVILLOS / Precio (Kg Vivo en Dólares)",
    10: "MINORISTA / Precio integrado 4 cortes INDEC [$/Kg]",
    11: "MERCADO INTERNO / Consumo Aparente (en miles de toneladas res  c/hueso)",
    12: "MERCADO INTERNO / Consumo per Capita (Kg./Hab.)",
    13: "MERCADO INTERNO / PER CAPITA - PROMEDIO MOVIL\n[kg./hab./año]",
    14: "EXPORTACION DE CARNE VACUNA / Volumen                 (en toneladas equivalentes  res con hueso)",
    15: "EXPORTACION DE CARNE VACUNA / Valor                        (en Miles de USD)",
    16: "EXPORTACION DE CARNE VACUNA / Precio (USD/toneladas res c/hueso)",
}


def _safe_quote_ident(name: Any, *, fallback: str = "col") -> str:
    """SQL 标识符安全引用：黑名单剔除注入字符 + 双引号包裹。

    审计 #21 的 _safe_identifier 白名单会拒绝带空格/斜杠/百分号的西语契约列名
    （如 "TRANSFORMACIÓN / Faena Total País (Cabezas)"）→ 全部回退 "col" → 插 0 行。
    这里改用黑名单（剔除 " ; ' ` 与空名），配合参数化 VALUES，注入安全性等价，
    且能保留契约列名原样。仅用于本模块动态 INSERT/建表，勿外扩。
    """
    cleaned = str(name).replace('"', "").replace(";", "").replace("'", "").replace("`", "")
    cleaned = cleaned.strip()
    if not cleaned:
        return fallback
    return cleaned


def _normalize_time_value(val: Any) -> tuple[int, int] | None:
    """把 MAGyP 时间列值规范化为 (year, month)。

    支持常见形态：datetime/Timestamp（"2026-05-01 00:00:00"）、"2026-05"、"05/2026"、
    "May-2026"、纯年份数字。解析失败返回 None（该行保持无 year/month，由必填校验拦截）。
    """
    import datetime as _dt

    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    if isinstance(val, _dt.datetime):
        return val.year, val.month
    if isinstance(val, _dt.date):
        return val.year, val.month
    if isinstance(val, (int, float)):
        y = int(val)
        return (y, None) if 1900 <= y <= 2100 else None
    s = str(val).strip()
    m = re.match(r"^(\d{4})[-/.](\d{1,2})(?:[-/.]\d{1,2})?$", s)  # 2026-05 / 2026-05-01
    if m:
        return int(m.group(1)), int(m.group(2))
    m = re.match(r"^(\d{1,2})[-/.](\d{4})$", s)  # 05/2026
    if m:
        return int(m.group(2)), int(m.group(1))
    try:
        dt = pd.to_datetime(s, errors="coerce")  # May-2026 / 1-may-2026 / 2026-05
        if dt is not pd.NaT:
            return dt.year, dt.month
    except Exception:
        pass
    return None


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
        col_name = _safe_quote_ident(key)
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

            cols = [_safe_quote_ident(c) for c in row.keys() if c not in ("index", "level_0")]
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
