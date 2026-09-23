"""阿根廷 IPCVA (Instituto de Promoción de la Carne Vacuna Argentina) 数据获取适配器。

数据来源：IPCVA Agrositio (https://ipcva.agrositio.com/)
下载方式：HTTP POST 表单 → BeautifulSoup 解析表格 → 写入源 DB。

旧版 ipcva.com.ar 已停止服务（全部 404），数据已迁移至 ipcva.agrositio.com。

6 个数据表：
1. ipcva_avg_weights       — 平均重量
2. ipcva_consumer_prices   — 消费者价格
3. ipcva_consumption       — 消费量
4. ipcva_precios_gancho    — 钩价
5. ipcva_precios_pie       — 活牛价格
6. ipcva_production        — 产量
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
import sqlite3
from datetime import datetime
from typing import Any

import aiohttp
from bs4 import BeautifulSoup

from backend.src.shared.core.ssrf import guarded_session
from backend.src.apps.crawler.cattle_global.infrastructure.shared.backup_guard import backup_db
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
)
from backend.src.apps.crawler.infrastructure.db.connection_factory import connect

logger = logging.getLogger(__name__)

SOURCE = "argentina_ipcva"


def _safe_identifier(name: Any, *, fallback: str = "col") -> str:
    """净化 SQL 标识符（列名/表名）：白名单校验，非法回退 fallback。

    与 base_collector._safe_identifier 等价实现（审计 #21）：_insert_rows 动态拼列名
    前必须白名单校验，禁止把未清洗的上游键名直接拼进 INSERT。

    修复（2026-09-07）：旧实现要求 cleaned[0].isalpha() or cleaned[0]=="_"，
    导致以数字开头的合法列名（如 IPCVA pie 表的价格区间列 "390_430"）被错误
    降级成 fallback "col"，INSERT 拼出 "col" 列名与库里真实列名 "390_430" 不匹配，
    整表 1116 行写入 0 行（"has no column named col"）。现改为仅做白名单校验：
    含 SQL 危险字符（" ' ; `）直接回退 fallback（防注入），否则要求全字符为
    字母/数字/下划线（Unicode 字母如 é/ñ/CJK 的 isalnum() 也返回 True，合规），
    空串回退 fallback。
    """
    s = str(name)
    # 含注入危险字符 → 直接拒绝（防注入），与白名单等价且更直观
    if any(ch in s for ch in ('"', "'", ";", "`")):
        return fallback
    cleaned = s.strip()
    if not cleaned:
        return fallback
    if all(c.isalnum() or c == "_" for c in cleaned):
        return cleaned
    return fallback

# IPCVA Agrositio 基础 URL
IPCVA_BASE_URL = "https://ipcva.agrositio.com"

# IPCVA 数据页面映射：table_name → URL path
# 实际路径在 /estadisticas/ 子目录下（PHP 页面），首页为新闻聚合页。
# 通过抓取 https://ipcva.agrositio.com/estadisticas/ 确认的路径：
IPCVA_PAGES = {
    "ipcva_avg_weights": "/estadisticas/vista_pesos_promedio.php",
    "ipcva_consumer_prices": "/estadisticas/vista_precios_consumidor.php",
    "ipcva_consumption": "/estadisticas/vista_consumos_promedio.php",
    "ipcva_precios_gancho": "/estadisticas/vista_precios.php?id=2",
    "ipcva_precios_pie": "/estadisticas/vista_precios.php?id=1",
    "ipcva_production": "/estadisticas/vista_produccion.php",
}

HTTP_TIMEOUT = 60
HTTP_RETRIES = 3
HTTP_DELAY = 2


async def fetch_argentina_ipcva(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 IPCVA Agrositio POST 表单获取 HTML 表格数据并写入源 DB。

    逐页面 POST 表单 → 用 BeautifulSoup 解析数据表格 → 写入 SQLite。
    增量模式：通过 fetch_state 表跳过已完成的页面。

    Args:
        source_db_path: 源 DB 路径（cattle_argentina.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    total_inserted = 0
    total_skipped = 0
    total_errors = 0

    conn = connect(source_db_path)
    conn.execute("PRAGMA foreign_keys=ON")

    # 确保元数据表
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT, last_data_date TEXT DEFAULT '',
            PRIMARY KEY (source, dataset, slice_key)
        )
    """)
    conn.commit()

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "es-AR,es;q=0.9,en;q=0.8,zh;q=0.7",
        "Content-Type": "application/x-www-form-urlencoded",
    }

    timeout = aiohttp.ClientTimeout(total=HTTP_TIMEOUT)

    try:
        async with guarded_session(headers=headers, timeout=timeout) as session:
            for table_name, url_path in IPCVA_PAGES.items():
                # 对齐 MAG adapter（argentina_mag.py:415）：移除 completed=1 增量门，
                # 每次增量均重抓；INSERT OR IGNORE + row_hash 主键保证幂等、不重复行。
                url = f"{IPCVA_BASE_URL}{url_path}"
                logger.info("IPCVA: fetching %s from %s", table_name, url)

                try:
                    # 构造 POST 参数并提交表单
                    post_data = _build_post_params(table_name)
                    html_text = await _fetch_page(session, url, table_name, data=post_data)

                    # 解析 HTML 中的数据表格（跳过表单 UI table）
                    rows = _parse_data_table(html_text, table_name)

                    if not rows:
                        logger.warning("IPCVA %s: no data rows parsed", table_name)
                        conn.execute(
                            "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,0,datetime('now'),'')",
                            (SOURCE, table_name, "latest"),
                        )
                        conn.commit()
                        total_skipped += 1
                        continue

                    # 确保表存在（full_refresh 时先删再建；破坏性写入前备份）
                    if full_refresh:
                        backup_db(source_db_path, "ipcva_drop_table")
                        conn.execute(f'DROP TABLE IF EXISTS "{table_name}"')
                        conn.commit()

                    # ── period_norm: 为阿根廷价格表添加标准化日期列 ──
                    if table_name in ("ipcva_precios_gancho", "ipcva_precios_pie"):
                        for row in rows:
                            raw_date = row.get("date")
                            pn = _compute_period_norm(raw_date) if raw_date else None
                            row["period_norm"] = pn
                    # ──────────────────────────────────────────────

                    _ensure_table_dynamic(conn, table_name, rows[0])

                    # 写入数据
                    count = _insert_rows(conn, table_name, rows)

                    # 提取最新数据的日期作为 last_data_date
                    last_date = _extract_last_date(rows)
                    # 只有当 last_date 非空时才标记 completed=1，否则下次仍会重试
                    completed = 1 if last_date else 0
                    conn.execute(
                        "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,?,?,datetime('now'),?)",
                        (SOURCE, table_name, "latest", completed, count, last_date or ""),
                    )
                    conn.commit()
                    total_inserted += count
                    logger.info("IPCVA %s: done, %d rows", table_name, count)

                except Exception as exc:
                    logger.warning("IPCVA %s: %s", table_name, exc)
                    total_errors += 1

    finally:
        try:
            _last = get_last_date(conn, "ipcva_consumer_prices", "date")
            record_fetch_meta(conn, "argentina_ipcva", last_date=_last, row_count=total_inserted)
        except Exception as _e:
            logger.warning(
                "Swallowed exception (non-fatal, observability added): %s",
                _e, exc_info=True,
            )
        conn.close()

    logger.info(
        "IPCVA fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted,
        total_skipped,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# POST 参数构造
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def _build_post_params(table_name: str) -> dict[str, Any]:
    """根据表名构造 IPCVA 表单 POST 参数。

    每个 IPCVA 页面是一个 PHP 表单，需要 POST 选择分类/产品/日期范围
    才能返回包含数据 table 的 HTML。

    Args:
        table_name: 数据表名（IPCVA_PAGES 中的 key）

    Returns:
        POST 表单参数字典（application/x-www-form-urlencoded 格式）
    """
    current_year = datetime.now().year

    if table_name == "ipcva_production":
        # 产量：年份范围 1999-当前，全选 8 个分类
        return {
            "ano_desde": "1999",
            "ano_hasta": str(current_year),
            "categorias[]": ["1", "2", "3", "4", "5", "6", "7", "8"],
            "tipo_grafico": "column",
            "procesar": "Procesar",
        }

    if table_name in ("ipcva_precios_pie", "ipcva_precios_gancho"):
        # 活牛价格 (id=1) / 钩价 (id=2)：月度范围 2004-01 到当前年底
        table_id = "1" if table_name == "ipcva_precios_pie" else "2"
        return {
            "id": table_id,
            "mes_desde": "01-01",
            "ano_desde": "2004",
            "mes_hasta": "12-31",
            "ano_hasta": str(current_year),
            "categorias[]": ["1", "2", "3", "4", "5", "6", "7"],
            "paises[]": ["1"],  # ARGENTINA only（主要数据）
            "tipo_grafico": "column",
            "procesar": "Procesar",
        }

    if table_name == "ipcva_consumer_prices":
        # 消费者价格：月度范围 1990-01 到当前年底，全选 28 种产品
        all_productos = [
            "10", "70", "15", "71", "72", "12", "86", "73", "14", "74",
            "16", "75", "76", "77", "87", "13", "78", "11", "79", "80",
            "81", "82", "17", "83", "88", "84", "89", "85",
        ]
        return {
            "mes_desde": "01-01",
            "ano_desde": "1990",
            "mes_hasta": "12-31",
            "ano_hasta": str(current_year),
            "productos[]": all_productos,
            "tipo_grafico": "column",
            "procesar": "Procesar",
        }

    if table_name == "ipcva_avg_weights":
        # 平均重量：月度范围 1999-01 到当前年底，全选 7 个分类
        return {
            "mes_desde": "01-01",
            "ano_desde": "1999",
            "mes_hasta": "12-31",
            "ano_hasta": str(current_year),
            "categorias[]": ["1", "2", "3", "4", "5", "6", "7"],
            "tipo_grafico": "column",
            "procesar": "Procesar",
        }

    if table_name == "ipcva_consumption":
        # 消费量：年份范围 1958-当前（年度数据，无月份选择）
        return {
            "ano_desde": "1958",
            "ano_hasta": str(current_year),
            "tipo_grafico": "column",
            "procesar": "Procesar",
        }

    # 默认：空 POST（仅 procesar），让服务端返回默认数据
    logger.warning("IPCVA: unknown table %s, using default POST params", table_name)
    return {"procesar": "Procesar"}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 辅助函数
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _extract_last_date(rows: list[dict[str, Any]]) -> str | None:
    """从解析后的数据行中提取最新日期。

    从最后一行往前扫描，跳过汇总行（如 "Promedio"、"Variación"、"Total"），
    取第一个真正的日期值。

    Args:
        rows: 解析后的数据行列表

    Returns:
        最新日期字符串，或 None
    """
    if not rows:
        return None

    # 常见日期列名模式
    date_col_patterns = (
        "date",
        "per_odo",
        "período",
        "a_o",
        "año",
        "period",
        "fecha",
        "mes",
        "ano",
    )

    # 从最后一行往前扫描（跳过汇总行）
    for row in reversed(rows):
        for pattern in date_col_patterns:
            for col_name, val in row.items():
                if pattern in col_name.lower() and val is not None:
                    val_str = str(val)
                    # 跳过汇总行标记
                    if val_str.lower() in ("promedio", "variación", "total", ""):
                        continue
                    # 检查是否是日期格式（含纯年份，如 2023）
                    if re.match(
                        r"^(?:[A-Z][a-z]{2}-\d{2}|\d{4}(?:-\d{2}){0,2}|\d{1,2}[-/]\w{3,}|\d{1,2}-\w{3,}-\d{2}|\d{4}(?:\.0)?)$",
                        val_str,
                    ):
                        # 纯年份（如 "2023" 或 "2023.0"）→ 返回整数年份
                        year_match = re.match(r"^(\d{4})(?:\.0)?$", val_str)
                        if year_match:
                            return year_match.group(1)
                        return val_str

    # 回退：取最后一个非汇总行的任意日期列值
    for row in reversed(rows):
        for col_name, val in row.items():
            if isinstance(val, str) and re.match(
                r"^(?:[A-Z][a-z]{2}-\d{2}|\d{4}(?:-\d{2}){0,2}|\d{1,2}[-/]\w{3,}|\d{1,2}-\w{3,}-\d{2}|\d{4}(?:\.0)?)$",
                val,
            ):
                if val.lower() not in ("promedio", "variación", "total"):
                    year_match = re.match(r"^(\d{4})(?:\.0)?$", val)
                    if year_match:
                        return year_match.group(1)
                    return val
        # 也检查数值型年份
        for col_name, val in row.items():
            if isinstance(val, (int, float)):
                val_str = str(int(val)) if isinstance(val, float) and val == int(val) else str(val)
                if re.match(r"^\d{4}$", val_str):
                    return val_str

    return None


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 页面下载
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

async def _fetch_page(
    session: aiohttp.ClientSession,
    url: str,
    table_name: str,
    data: dict[str, Any] | None = None,
) -> str:
    """下载页面 HTML（含重试），支持 GET 和 POST。

    Args:
        session: aiohttp session
        url: 目标 URL
        table_name: 表名（用于日志）
        data: POST 表单数据（None 时使用 GET）

    Returns:
        HTML 文本

    Raises:
        RuntimeError: 全部重试失败
    """
    for attempt in range(HTTP_RETRIES):
        try:
            if data is not None:
                async with session.post(url, data=data) as resp:
                    if resp.status == 404:
                        logger.warning(
                            "IPCVA %s: HTTP 404, URL may have changed: %s",
                            table_name,
                            url,
                        )
                        raise RuntimeError(f"HTTP 404 for {url}")
                    if resp.status != 200:
                        raise RuntimeError(f"HTTP {resp.status}")
                    html_text = await resp.text()
            else:
                async with session.get(url) as resp:
                    if resp.status == 404:
                        logger.warning(
                            "IPCVA %s: HTTP 404, URL may have changed: %s",
                            table_name,
                            url,
                        )
                        raise RuntimeError(f"HTTP 404 for {url}")
                    if resp.status != 200:
                        raise RuntimeError(f"HTTP {resp.status}")
                    html_text = await resp.text()
            return html_text
        except Exception as exc:
            if attempt == HTTP_RETRIES - 1:
                raise
            logger.warning(
                "IPCVA %s: retry %d/%d: %s",
                table_name,
                attempt + 1,
                HTTP_RETRIES,
                exc,
            )
            await asyncio.sleep(HTTP_DELAY)

    # 不应到达此处
    raise RuntimeError(f"Failed to fetch {url} after {HTTP_RETRIES} retries")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# HTML 表格解析
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _parse_data_table(html_text: str, table_name: str) -> list[dict[str, Any]]:
    """解析 IPCVA Agrositio POST 返回的 HTML 页面中的数据表格。

    策略：
    1. 找到所有 <table> 元素
    2. 选列数一致性最高的 table（数据 table 每行列数稳定，表单 UI table 则波动大）
    3. 跳过 ≤10 行的 table（肯定是 UI table）
    4. 识别并提取表头行 + 数据行
    5. 跳过标题行（如 "Precios al Consumidor..."）和 "Exportar a XLS" 行

    Args:
        html_text: POST 返回的 HTML 文本
        table_name: 表名（用于日志）

    Returns:
        数据行列表（每行为 dict，含 cleaned 列名）
    """
    soup = BeautifulSoup(html_text, "html.parser")
    all_tables = soup.find_all("table")

    if not all_tables:
        logger.warning("IPCVA %s: no <table> elements found in HTML", table_name)
        return []

    # 选择数据 table：用列数一致性而非行数
    # 表单 UI table（如 vista_produccion.php）可能有数千个 cell（渲染了所有 select option），
    # 但其每行 cell 数波动极大。数据 table 每行 cell 数稳定。
    def _table_score(t) -> tuple[int, int]:
        """返回 (一致性得分, 总行数)。得分 = 出现最多的列数的行数。"""
        trs = t.find_all("tr")
        cell_counts: dict[int, int] = {}
        for tr in trs:
            n = len(tr.find_all(["td", "th"]))
            if n > 0:
                cell_counts[n] = cell_counts.get(n, 0) + 1
        if not cell_counts:
            return (0, 0)
        best_count = max(cell_counts.values())  # 最常见列数的出现次数
        return (best_count, len(trs))

    # 跳过 ≤10 行的 table
    candidates = [(score, t) for t in all_tables if (score := _table_score(t))[1] > 10]
    if not candidates:
        logger.warning("IPCVA %s: no candidate tables with >10 rows", table_name)
        return []

    # 选得分最高的 table。
    # 当得分相同时（如 precios_gancho 有两个 1116-row table），
    # 优先选没有"异常大行"的 table（某些 table 的第一行是合并了所有单元格的
    # 一个 <td>，被 BS 解析成数千个 cell）。
    def _tiebreaker_key(item):
        score, t = item
        # 检查 table 中是否有超过 100 个 cell 的行
        has_outlier = any(
            len(tr.find_all(["td", "th"])) > 100
            for tr in t.find_all("tr")
        )
        return (score[0], not has_outlier, score[1])

    best_table = max(candidates, key=_tiebreaker_key)[1]
    all_trs = best_table.find_all("tr")

    logger.debug("IPCVA %s: data table has %d rows (of %d total tables, score=%d)",
                 table_name, len(all_trs), len(all_tables), _table_score(best_table)[0])

    # ── 定位表头行 ──
    # IPCVA 数据 table 结构（多种模式）：
    #
    # 模式 A（大多数表，如 avg_weights, consumer_prices）：
    #   Row 0: 标题行（单 cell）
    #   Row 1: 列头行（与数据行列数相同）
    #   Row 2..N-1: 数据行
    #
    # 模式 B（precios_pie/gancho：header 列数 < 数据列数）：
    #   Row 0: 标题行
    #   Row 1-N: 分组标题行（单 cell，如 "ARGENTINA"）
    #   Row K: 列头行（7 cells）
    #   Row K+1..: 数据行（8 cells，多一列日期）
    #
    # 模式 C（production：有 merged title row）：
    #   Row 0: merged 标题行（3 cells）
    #   Row 1: 列头行（21 cells）
    #   Row 2..: 数据行（21 cells）
    #
    # 策略：最常见列数 = 数据行格式，其第一次出现的前一行即为 header。

    # 统计各列数的出现频率
    col_count_freq: dict[int, int] = {}
    col_count_first_idx: dict[int, int] = {}
    for i, tr in enumerate(all_trs):
        cells = tr.find_all(["td", "th"])
        if not cells:
            continue
        n = len(cells)
        if n <= 1:
            continue
        cell_texts = [c.get_text(strip=True) for c in cells]
        first_cell = cell_texts[0].lower() if cell_texts else ""
        # 跳过表单 UI 文本行
        if first_cell in ("vista de datos", "por fecha", "desde", "categoria:", "país/es:"):
            continue
        if first_cell in ("exportar a xls", "barras", "lineas", "columnas", "area"):
            continue
        col_count_freq[n] = col_count_freq.get(n, 0) + 1
        if n not in col_count_first_idx:
            col_count_first_idx[n] = i

    if not col_count_freq:
        logger.warning("IPCVA %s: could not locate header row in data table", table_name)
        return []

    # 最常见的列数 = 数据行格式
    most_common_n = max(col_count_freq, key=lambda k: col_count_freq[k])
    first_data_idx = col_count_first_idx[most_common_n]

    # 决定 header 位置。
    # 从 first_data_idx-1 往前扫描，找"看起来最像 header"的行：
    # - 多单元格（>1）
    # - 第一列不是数字/日期格式（数据行特征）
    # - 在所有候选中选列数最多的（因为 sub-header 往往列数较少）

    def _is_header_candidate(cell_texts: list[str]) -> bool:
        """判断一行是否可能是表头候选。"""
        if len(cell_texts) <= 1:
            return False
        first = cell_texts[0].lower()
        if first in ("exportar a xls", "barras", "lineas", "columnas", "area"):
            return False
        if first in ("vista de datos", "por fecha", "desde", "categoria:", "país/es:"):
            return False
        # 日期格式 → 数据行（不是 header）
        if re.match(r"^\d{1,2}[-/]\w{3,}", first):  # "16-ago-04"
            return False
        if re.match(r"^\w{3}-\d{2}$", first):  # "Ene-99"
            return False
        # 纯数字开头但非日期 → 可能是价格范围 header（如 "390-430"）
        if re.match(r"^\d", first):
            # 数字范围格式（如 "390-430", "520+"）→ header
            if re.match(r"^\d+[-+]\d*$", first):
                return True
            # 年份（如 "1999", "2024"）→ 可能是数据行或 header
            if re.match(r"^\d{4}$", first):
                return True
            # 其他纯数字开头 → 数据行
            return False
        return True

    header_idx = -1
    best_header_n = 0
    for back in range(1, min(first_data_idx + 1, 8)):
        candidate = first_data_idx - back
        if candidate < 0:
            break
        tr = all_trs[candidate]
        cells = tr.find_all(["td", "th"])
        texts = [c.get_text(strip=True) for c in cells]
        if _is_header_candidate(texts) and len(cells) > best_header_n:
            header_idx = candidate
            best_header_n = len(cells)

    if header_idx < 0:
        # 找不到明确的 header，用 first_data_idx 自身
        header_idx = first_data_idx
        first_data_idx = header_idx + 1

    # 检查 header 是否太「窄」：如果 header 列数远小于数据列数（< 50%），
    # 且 first_data_idx 对应的行看起来更像 header（第一个 cell 非日期/数字），
    # 则把 first_data_idx 提升为 header。
    # 场景：production 表，Row 0 是 3-cell merged title，Row 1 是 21-cell 真实 header，
    # 当前 header_idx=0, first_data_idx=1。
    header_cells = all_trs[header_idx].find_all(["td", "th"])
    header_n = len(header_cells)
    first_data_cells = all_trs[first_data_idx].find_all(["td", "th"]) if first_data_idx < len(all_trs) else []
    first_data_texts = [c.get_text(strip=True) for c in first_data_cells]
    if (header_n < most_common_n * 0.5
            and len(first_data_cells) == most_common_n
            and _is_header_candidate(first_data_texts)):
        # 提升 first_data_idx 为 header
        logger.debug(
            "IPCVA %s: promoting first_data_idx %d (%d cells) to header, "
            "overriding header_idx %d (%d cells)",
            table_name, first_data_idx, len(first_data_cells), header_idx, header_n,
        )
        header_idx = first_data_idx
        first_data_idx = header_idx + 1
        header_cells = first_data_cells
        header_n = len(header_cells)

    if header_idx < 0:
        logger.warning("IPCVA %s: could not locate header row in data table", table_name)
        return []

    # 提取表头
    headers: list[str] = []
    for cell in header_cells:
        headers.append(_clean_col_name(cell.get_text(strip=True)))

    # 如果 header 列数 < 数据列数（模式 B），在前面补充日期列名
    if header_n < most_common_n:
        headers.insert(0, "date")

    # 处理重复列名（如 ipcva_production 的两组同名列：绝对值 + 百分比）
    # 第二组加 _pct 后缀
    seen: dict[str, int] = {}
    deduped: list[str] = []
    for h in headers:
        if h in seen:
            seen[h] += 1
            deduped.append(f"{h}_pct")
        else:
            seen[h] = 1
            deduped.append(h)
    headers = deduped

    if not headers:
        logger.warning("IPCVA %s: empty header row", table_name)
        return []

    # ── 提取数据行 ──
    all_rows: list[dict[str, Any]] = []
    for tr in all_trs[first_data_idx:]:
        cells = tr.find_all(["td", "th"])
        if not cells:
            continue

        cell_texts = [c.get_text(strip=True) for c in cells]

        # 跳过单单元格行（"Exportar a XLS" 等）
        if len(cell_texts) <= 1:
            continue

        # 跳过图表类型选择器行和 Exportar 行
        first = cell_texts[0].lower() if cell_texts else ""
        if any(kw in first for kw in ("barras", "lineas", "columnas", "area", "exportar")):
            continue

        row: dict[str, Any] = {}
        for idx, val in enumerate(cell_texts):
            # 确定列名
            if idx < len(headers):
                col_name = headers[idx]
            else:
                col_name = f"col_{idx}"

            # 空值标记 → 存为 None
            if val in ("-", "", ".", "N/A", "n/a", "s/d", "S/D"):
                row[col_name] = None
                continue

            # 尝试转为数值（处理西班牙语数字格式：1.234,56）
            num_val = _try_parse_number(val)
            if num_val is not None:
                row[col_name] = num_val
            else:
                row[col_name] = val

        if row:
            all_rows.append(row)

    logger.info("IPCVA %s: parsed %d data rows from data table", table_name, len(all_rows))
    return all_rows


# ── period_norm 辅助：DD-mon-YY → YYYY-MM ──
_MONTH_ABBR_MAP: dict[str, int] = {
    "ene": 1, "jan": 1, "feb": 2, "mar": 3,
    "abr": 4, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "ago": 8, "aug": 8, "sep": 9,
    "oct": 10, "nov": 11, "dic": 12, "dec": 12,
}


def _compute_period_norm(date_str: str) -> str | None:
    """将 'DD-mon-YY' 转为 'YYYY-MM'；无法解析返回 None。

    月份缩写兼容西班牙语/英语（sep/oct/dic 与英语重叠）。
    年份 2 位 → 补全为 20xx。
    """
    if not date_str or not isinstance(date_str, str):
        return None
    parts = date_str.strip().split("-")
    if len(parts) != 3:
        return None
    mon_key = parts[1].lower()
    month = _MONTH_ABBR_MAP.get(mon_key)
    if month is None:
        return None
    try:
        yy = int(parts[2])
    except ValueError:
        return None
    year = 2000 + yy if yy < 100 else yy
    return f"{year:04d}-{month:02d}"
# ──────────────────────────────────────────


def _try_parse_number(val: str) -> float | None:
    """尝试将西班牙语格式的字符串转为浮点数。

    处理格式：1.234,56 → 1234.56,  -1.234,56 → -1234.56
    也处理带货币符号的值如 "$ 2.146,18"。
    """
    if not val or not isinstance(val, str):
        return None

    cleaned = val.strip()

    # 去除货币符号前缀
    if cleaned.startswith("$"):
        cleaned = cleaned[1:].strip()

    # 处理百分比
    if cleaned.endswith("%"):
        cleaned = cleaned[:-1].strip()
        try:
            return float(cleaned.replace(".", "").replace(",", "."))
        except ValueError:
            return None

    # 处理带千位分隔符的数字（西班牙语：点号是千位分隔符，逗号是小数点）
    if re.match(r"^-?\d{1,3}(\.\d{3})*(,\d+)?$", cleaned):
        cleaned = cleaned.replace(".", "").replace(",", ".")
        try:
            return float(cleaned)
        except ValueError:
            return None

    # 纯数字
    try:
        return float(cleaned)
    except ValueError:
        return None


# 上游表头变音符号漂移修正（2026-09-06 实测定根因）：
# Agrositio vista_precios.php?id=1 曾把 "Novillo de Exportación" 表头写成无变音
# "Novillo de Exportacion"，解析键与既有 schema 列名（带 é）不一致，导致
# _insert_rows 每行 INSERT 均抛 "no column named ..." 被静默吞掉、表恒空。
# 显式别名：把去变音变体映射回既有 schema 规范列名（兼容上游两种写法）。
_COL_NAME_ALIASES = {
    "novillo_de_exportacion": "Novillo_de_Exportación",
}


def _clean_col_name(name: str) -> str:
    """清理列名：去除特殊字符、空白；并校正已知变音符号漂移变体。"""
    name = name.strip()
    name = re.sub(r"[^\w\u4e00-\u9fff]+", "_", name)
    name = name.strip("_") or "col"
    return _COL_NAME_ALIASES.get(name.lower(), name)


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
        elif val is None:
            # None（S/D 等空值标记）→ 很可能是数值列，用 REAL
            col_defs.append(f'"{col_name}" REAL')
        else:
            col_defs.append(f'"{col_name}" TEXT')

    col_defs.append('"row_hash" TEXT PRIMARY KEY')
    create_sql = f'CREATE TABLE IF NOT EXISTS "{table_name}" ({", ".join(col_defs)})'
    conn.execute(create_sql)
    conn.commit()


def _insert_rows(conn: sqlite3.Connection, table: str, rows: list[dict]) -> int:
    """批量插入行（含 row_hash 去重）。

    返回「真正新增」行数（INSERT OR IGNORE 的 rowcount：0 = 重复/被忽略）。
    任一行的写入异常不再静默：累计 error 并 WARNING 首错；存在失败时 raise，
    使外层按表记 total_errors 且不写 completed=1 —— 堵住“0 行入库仍标完成”的掩盖链
    （2026-09-06 ipcva_precios_pie 空表根因之一）。
    """
    inserted = 0
    errors = 0
    first_err: Exception | None = None
    for row in rows:
        stable = str(sorted(row.items()))
        rh = hashlib.md5(stable.encode("utf-8")).hexdigest()
        row["row_hash"] = rh

        cols = [_safe_identifier(c) for c in row.keys() if c not in ("index", "level_0")]
        quoted = ", ".join(f'"{c}"' for c in cols)
        placeholders = ", ".join("?" for _ in cols)
        values = tuple(row.get(c) for c in cols)

        try:
            cur = conn.execute(
                f'INSERT OR IGNORE INTO "{table}" ({quoted}) VALUES ({placeholders})',
                values,
            )
            if cur.rowcount and cur.rowcount > 0:
                inserted += 1
        except Exception as exc:
            errors += 1
            if first_err is None:
                first_err = exc
                logger.warning(
                    "IPCVA %s: insert row failed (%d/%d): %s | cols=%s",
                    table, errors, len(rows), exc, cols,
                )

    conn.commit()
    if errors:
        raise ValueError(
            f"{table}: {errors}/{len(rows)} rows failed to insert; first error: {first_err}"
        )
    if inserted == 0 and rows:
        logger.info("IPCVA %s: no new rows (up to date, %d rows re-checked)", table, len(rows))
    return inserted
