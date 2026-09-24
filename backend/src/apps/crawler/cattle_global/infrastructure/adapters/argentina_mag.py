"""阿根廷 MAG (Mercado Agro Ganadero) 数据获取适配器。

数据来源：MAG 网站 (http://www.mercadoagroganadero.com.ar)
下载方式：HTTP GET HTML 页面 → BeautifulSoup 解析表格 → 写入源 DB。

共 11 个数据源：
1.  mag_precios_categoria   — 6大品类价格 (hacienda1/haciinfo000502)
2.  mag_precios_ruca        — Ruca分类价格 (hacienda1/haciinfo000002)
3.  mag_movimientos         — 日度牛只流动 (hacienda1/haciinfo000005)
4.  mag_totales_cabezas     — 日度总头数/金额/INMAG (hacienda2/haciinfo000011)
5.  mag_igmag               — IGMAG指数 (hacienda2/haciinfo000014)
6.  mag_arrendamientos      — 牧场租赁指数 (hacienda2/haciinfo000013)
7.  mag_entrada_provincia   — 按省份入场 (hacienda1/haciinfo000003)
8.  mag_entrada_consignatario — 按委托商入场 (hacienda1/haciinfo000006)
9.  mag_analitico_precios   — 逐笔交易明细 (hacienda6/haciinfo000224)
10. mag_resumen_precios     — 按品类+种族+体重段汇总 (hacienda6/haciinfo000225)
11. mag_novillitos_401      — 小阉牛401-420kg专项价格 (hacienda6/haciinfo000307)
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
from datetime import date, datetime, timedelta
from typing import Any

import aiohttp
from bs4 import BeautifulSoup

from backend.src.shared.core.ssrf import guarded_session
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
)
from backend.src.apps.crawler.infrastructure.db.connection_factory import connect

logger = logging.getLogger(__name__)

SOURCE = "argentina_mag"

MAG_BASE_URL = "https://www.mercadoagroganadero.com.ar"

# 冷启动回溯起点：一键更新时若库内无游标（空库/首次跑），从此日期逐日抓到今天。
# 实测 MAG 可服务至不早于 2015 的逐日报告（01/01/2015 有真实响应），故以此为"上游最早可用"边界。
# 需要更早历史时下调此常量即可（配合游标续跑，超长回溯会自动分多轮完成）。
MAG_HISTORY_FLOOR = date(2015, 1, 1)


def _parse_ddmmyyyy(day: str) -> date:
    """'DD/MM/YYYY' → date（回溯游标与日志用）。"""
    return datetime.strptime(day, "%d/%m/%Y").date()


def _get_backfill_cursor(conn) -> date | None:
    """读取回溯游标：上一次一键更新已处理到的日期。

    Returns:
        date 或 None（无游标＝冷启动/空库）
    """
    try:
        row = conn.execute("SELECT value FROM mag_meta WHERE key='backfill_cursor'").fetchone()
    except Exception:  # 表尚未建立时安全降级为冷启动
        return None
    if not row or not row[0]:
        return None
    try:
        return date.fromisoformat(row[0])
    except Exception:
        return None


def _set_backfill_cursor(conn, day: date) -> None:
    """持久化回溯游标（每抓完一天调用一次）。

    游标独立于"库内最新数据日期"：即使某天上游无数据（无行写入），
    游标也前进，避免冷启动回溯在空数据日期上反复重抓、原地打转。
    撞 600s 超时时已提交的游标保证下轮从断点续跑。
    """
    # 自给自足：表不存在时先建（便于被 fetch 之外的地方/测试直接调用）
    conn.execute("""
        CREATE TABLE IF NOT EXISTS mag_meta (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    """)
    conn.execute(
        "INSERT OR REPLACE INTO mag_meta(key, value) VALUES('backfill_cursor', ?)",
        (day.isoformat(),),
    )
    conn.commit()


def _mag_latest_data_date(conn) -> date | None:
    """查询库内已有 MAG 数据的最新日期。

    用于首次引入游标时的基线：遍历所有 MAG 表，取 fecha/date 列的 MAX。
    表或列不存在时跳过（建表是动态的，冷启动初期可能尚无这些表）。
    """
    latest: date | None = None
    for src in DATA_SOURCES:
        table = _safe_identifier(src["table"], fallback="")
        if not table:
            continue
        try:
            cols = {r[1] for r in conn.execute(f'PRAGMA table_info("{table}")')}
        except Exception:
            continue
        for col in ("fecha", "date"):
            if col not in cols:
                continue
            try:
                row = conn.execute(f'SELECT MAX("{col}") FROM "{table}"').fetchone()
            except Exception:
                continue
            raw = row[0] if row else None
            if not raw:
                continue
            try:
                parsed = date.fromisoformat(str(raw)[:10])
            except Exception:
                continue
            if latest is None or parsed > latest:
                latest = parsed
            break
    return latest


def _compute_backfill_dates(conn) -> list[str]:
    """计算一键更新需补抓的日期列表（DD/MM/YYYY 字符串）。

    缺口自愈逻辑（backfill 与一键更新合一，同走这一条路径）：
    - 有游标 → 从 游标+1天 到 今天：补中间缺口（如阿根廷 8-21 后断档）。
    - 无游标 + 库内已有数据 → 从 数据最新日+1天 到 今天（首次引入游标时的基线，
      避免把"已有数据的库"误判成冷启动而从头回溯整段历史）。
    - 无游标 + 库内无数据 → 从 MAG_HISTORY_FLOOR 到 今天：冷启动回溯到上游最早可用。
    若数据库已是最新，则列表仅含今天，等价于原来的增量抓取。
    """
    cursor = _get_backfill_cursor(conn)
    if cursor is not None:
        start = cursor + timedelta(days=1)
    else:
        latest_data = _mag_latest_data_date(conn)
        start = (latest_data + timedelta(days=1)) if latest_data else MAG_HISTORY_FLOOR
    end = date.today()

    # 始终保留"今天"：游标已到今天时区间为空，但每日更新仍需重抓今天，
    # 以捕获当日盘中更新（INSERT OR IGNORE + row_hash 幂等，重复抓取不产生重复行）。
    if start > end:
        start = end

    days: list[str] = []
    cur = start
    while cur <= end:
        days.append(cur.strftime("%d/%m/%Y"))
        cur += timedelta(days=1)
    return days


def _safe_identifier(name: Any, *, fallback: str = "col") -> str:
    """净化 SQL 标识符（列名/表名）：白名单校验，非法回退 fallback。

    与 base_collector._safe_identifier 等价实现（审计 #21）：_insert_rows 动态拼列名
    前必须白名单校验，禁止把未清洗的上游键名直接拼进 INSERT。

    修复（2026-09-07）：旧实现要求 cleaned[0].isalpha() or cleaned[0]=="_"，
    会拒掉以数字开头的合法列名（如价格区间列 "390_430"）→ 降级成 "col" →
    INSERT 拼出错误列名。现改为仅做白名单校验：含 SQL 危险字符（" ' ; `）直接
    回退 fallback（防注入），否则要求全字符为字母/数字/下划线（Unicode 字母
    如 é/ñ 的 isalnum() 也返回 True），空串回退 fallback。
    （与 argentina_ipcva._safe_identifier 同源修复，防止同一类缺陷在 MAG 复现。）
    """
    s = str(name)
    if any(ch in s for ch in ('"', "'", ";", "`")):
        return fallback
    cleaned = s.strip()
    if not cleaned:
        return fallback
    if all(c.isalnum() or c == "_" for c in cleaned):
        return cleaned
    return fallback

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 11 个 MAG 数据源配置
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

DATA_SOURCES: list[dict[str, Any]] = [
    # 端点1: 6大品类价格（使用 txtFechaIni/txtFechaFin）
    {
        "key": "mag_precios_categoria",
        "table": "mag_precios_categoria",
        "dll": "hacienda1.dll",
        "endpoint": "haciinfo000502",
        "date_params": "txtFechaIni_txtFechaFin",
        "cn_name": "MAG 6大品类价格",
    },
    # 端点2: Ruca分类价格（使用 txtFechaIni/txtFechaFin）
    {
        "key": "mag_precios_ruca",
        "table": "mag_precios_ruca",
        "dll": "hacienda1.dll",
        "endpoint": "haciinfo000002",
        "date_params": "txtFechaIni_txtFechaFin",
        "cn_name": "MAG Ruca分类价格",
    },
    # 端点3: 日度牛只流动（使用 txtFecha）
    {
        "key": "mag_movimientos",
        "table": "mag_movimientos",
        "dll": "hacienda1.dll",
        "endpoint": "haciinfo000005",
        "date_params": "txtFecha",
        "cn_name": "MAG 日度牛只流动",
    },
    # 端点4: 日度总头数/金额/INMAG（使用 txtFechaIni/txtFechaFin）
    {
        "key": "mag_totales_cabezas",
        "table": "mag_totales_cabezas",
        "dll": "hacienda2.dll",
        "endpoint": "haciinfo000011",
        "date_params": "txtFechaIni_txtFechaFin",
        "cn_name": "MAG 日度总头数/INMAG",
    },
    # 端点5: IGMAG指数（使用 txtFechaIni/txtFechaFin）
    {
        "key": "mag_igmag",
        "table": "mag_igmag",
        "dll": "hacienda2.dll",
        "endpoint": "haciinfo000014",
        "date_params": "txtFechaIni_txtFechaFin",
        "cn_name": "MAG IGMAG指数",
    },
    # 端点6: 牧场租赁指数（使用 txtFechaIni/txtFechaFin）
    {
        "key": "mag_arrendamientos",
        "table": "mag_arrendamientos",
        "dll": "hacienda2.dll",
        "endpoint": "haciinfo000013",
        "date_params": "txtFechaIni_txtFechaFin",
        "cn_name": "MAG 牧场租赁指数",
    },
    # 端点7: 按省份入场（使用 txtFecha）
    {
        "key": "mag_entrada_provincia",
        "table": "mag_entrada_provincia",
        "dll": "hacienda1.dll",
        "endpoint": "haciinfo000003",
        "date_params": "txtFecha",
        "cn_name": "MAG 按省份入场",
    },
    # 端点8: 按委托商入场（使用 txtFecha，需 consignatario 参数）
    {
        "key": "mag_entrada_consignatario",
        "table": "mag_entrada_consignatario",
        "dll": "hacienda1.dll",
        "endpoint": "haciinfo000006",
        "date_params": "txtFecha",
        "cn_name": "MAG 按委托商入场",
    },
    # 端点9: 逐笔交易明细（使用 txtFechaIni/txtFechaFin）
    {
        "key": "mag_analitico_precios",
        "table": "mag_analitico_precios",
        "dll": "hacienda6.dll",
        "endpoint": "haciinfo000224",
        "date_params": "txtFechaIni_txtFechaFin",
        "cn_name": "MAG 逐笔交易明细",
    },
    # 端点10: 按品类+种族+体重段汇总（使用 txtFechaIni/txtFechaFin）
    {
        "key": "mag_resumen_precios",
        "table": "mag_resumen_precios",
        "dll": "hacienda6.dll",
        "endpoint": "haciinfo000225",
        "date_params": "txtFechaIni_txtFechaFin",
        "cn_name": "MAG 价格汇总",
    },
    # 端点11: 小阉牛401-420kg专项价格（使用 txtFechaIni/txtFechaFin）
    {
        "key": "mag_novillitos_401",
        "table": "mag_novillitos_401",
        "dll": "hacienda6.dll",
        "endpoint": "haciinfo000307",
        "date_params": "txtFechaIni_txtFechaFin",
        "cn_name": "MAG 小阉牛401-420kg价格",
    },
]

# 端点8 (haciinfo000006 ENTRADA POR CONSIGNATARIO) 的委托商清单。
# 来自页面 <select name="LisConsignatario"> 的选项值（编码）。
# 注意：表单字段名是 LisConsignatario（不是 consignatario），GET 通道，
# 每个委托商返回一份报表。值 "0"=Sin especificar 返回空报告，不采集。
CONSIGNATARIOS: list[tuple[str, str]] = [
    ("445", "A. J. MENDIZABAL Y CIA. S.A."),
    ("32", "AGUIRRE URRETA JORGE S.A."),
    ("15", "ALZAGA UNZUE Y CIA. S.A."),
    ("50", "ASOC. DE COOP. ARGENTINAS C.L."),
    ("57", "BALCARCE Y CIA. S.R.L."),
    ("101", "BRANDEMANN CONSIGNATARIA S.R.L"),
    ("93", "BRAZZOLA Y CIA. S.R.L."),
    ("110", "CAMPOS Y GANADOS S.A."),
    ("118", "CASA MASSOLA S.A."),
    ("82", "CASA USANDIZAGA S.A."),
    ("18", "COLOMBO Y COLOMBO S.A."),
    ("165", "COLOMBO Y MAGLIANO SA A.G.Y C."),
    ("72", "CONSIGNATARIA BLANES S.R.L."),
    ("176", "CONSIGNATARIA MELICURA S.A."),
    ("62", "CONSIGNATARIA NIEVA Y CIA. S.A"),
    ("200", "CRESPO Y RODRIGUEZ S.A."),
    ("24", "DANIEL BLANCO Y CIA. S.A."),
    ("218", "DOTRAS - GANLY S.R.L."),
    ("381", "ENRIQUE IRIARTE VILLANUEVA SA"),
    ("257", "FERIAS AGROAZUL S.A."),
    ("285", "GAHAN Y CIA. S.A."),
    ("290", "GANADERA SALLIQUELO S.A."),
    ("520", "GANANOR PUJOL S.A."),
    ("235", "GOENAGA BIAUS S.R.L."),
    ("320", "GOGORZA Y CIA. S.R.L."),
    ("71", "GREGORIO ABERASTURI S.R.L."),
    ("597", "H. NIEVA Y ASOCIADOS S.R.L."),
    ("335", "HARRINGTON Y LAFUENTE S.A.C.A."),
    ("340", "HEGUY HNOS. Y CIA. S.A.C y A."),
    ("38", "HOURCADE ALBELO Y Cia. S.A."),
    ("599", "IREY IZCURDIA Y CIA. S.A."),
    ("92", "JAUREGUI LORDA S.R.L."),
    ("52", "LANUSSE-SANTILLAN Y CIA. S.A."),
    ("68", "LARTIRIGOYEN & OROMI S.A."),
    ("425", "LLORENTE - DURANDONA S.A."),
    ("430", "MADELAN S.A."),
    ("389", "MARTIN G. LALOR S.A."),
    ("465", "MONASTERIO TATTERSALL S.A."),
    ("310", "PEDRO GENTA Y CIA. S.A."),
    ("414", "S.L. LEDESMA Y CIA. S.A."),
    ("538", "SAENZ VALIENTE, BULLRICH Y CIA"),
    ("545", "SANTAMARINA E HIJOS S.A."),
    ("48", "UMC S.A."),
    ("596", "WALLACE HERMANOS S.A."),
]

HTTP_TIMEOUT = 30
HTTP_RETRIES = 3
HTTP_DELAY = 2


async def fetch_argentina_mag(
    source_db_path: str,
    full_refresh: bool = False,
    target_date: str | None = None,
) -> dict:
    """从 MAG 网站解析 HTML 表格数据并写入源 DB。

    逐端点下载 HTML → 用 BeautifulSoup 解析表格 → 写入 SQLite。
    增量模式：通过 fetch_state 表跳过已完成的端点。

    Args:
        source_db_path: 源 DB 路径（cattle_argentina.db）
        full_refresh: 是否全量刷新

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    total_inserted = 0
    total_skipped = 0
    total_errors = 0

    conn = connect(source_db_path)
    conn.execute("PRAGMA foreign_keys=ON")

    # 确保元数据表（与 IPCVA/MAGyP 共用）
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT, last_data_date TEXT DEFAULT '',
            PRIMARY KEY (source, dataset, slice_key)
        )
    """)
    conn.commit()

    # 回溯游标表（缺口自愈用）：记录已处理到的日期，支持跨轮续跑
    conn.execute("""
        CREATE TABLE IF NOT EXISTS mag_meta (
            key TEXT PRIMARY KEY,
            value TEXT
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
    }

    timeout = aiohttp.ClientTimeout(total=HTTP_TIMEOUT)

    # 日期范围：
    # - target_date 显式传入 → 只抓该日（手动回溯/测试，行为不变）
    # - 不传（一键更新路径）→ 按游标计算缺失日期列表：补中间缺口 + 冷启动回溯
    if target_date:
        date_list = [target_date]
    else:
        date_list = _compute_backfill_dates(conn)
        if len(date_list) > 1:
            logger.info(
                "MAG 缺口自愈：需补抓 %d 天（%s ~ %s），逐日抓取中",
                len(date_list),
                date_list[0],
                date_list[-1],
            )

    try:
        async with guarded_session(headers=headers, timeout=timeout) as session:
            for today_str in date_list:
                for src in DATA_SOURCES:
                    key = src["key"]
                    table_name = src["table"]

                    # 已取消 completed=1 跳过逻辑（ADR：数据应始终可重新抓取）。
                    # INSERT OR IGNORE + row_hash 主键保证幂等，重复抓取不产生重复行，
                    # 因此不再需要 completed 作为"永久不再抓取"的阻塞开关。
                    # full_refresh 参数保留以备将来按需强制全量，但不作为跳过条件。

                    logger.info("MAG: fetching %s (%s)", key, src["cn_name"])

                    try:
                        # 端点8（按委托商入场）需按 LisConsignatario 循环采集
                        if key == "mag_entrada_consignatario":
                            rows = await _collect_consignatario(session, src, today_str)
                        else:
                            # 构建 URL 和查询参数
                            url, params = _build_url_params(src, today_str)

                            # 下载 HTML
                            html_text = await _fetch_page(session, url, params, key)

                            # 解析表格
                            rows = _parse_mag_html(html_text, key, today_str)

                        if not rows:
                            logger.warning("MAG %s: no data rows parsed (source may not have updated yet)", key)
                            # 不标记 completed=1：空数据可能是源未更新或临时故障，下次增量应重试
                            conn.execute(
                                "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,0,0,datetime('now'),'')",
                                (SOURCE, key, "latest"),
                            )
                            conn.commit()
                            total_skipped += 1
                            continue

                        # 确保表存在（样本取所有行的列键并集，避免首行缺列导致 ALTER 漏补）
                        _ensure_table_dynamic(conn, table_name, _union_sample(rows))

                        # 写入数据
                        count = _insert_rows(conn, table_name, rows)

                        # 记录采集状态（不标记 completed=1，下次增量始终重试）
                        # INSERT OR IGNORE + row_hash 保证幂等，重复抓取安全
                        last_date = _extract_last_date(rows)
                        conn.execute(
                            "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,0,?,datetime('now'),?)",
                            (SOURCE, key, "latest", count, last_date or ""),
                        )
                        conn.commit()
                        total_inserted += count
                        logger.info("MAG %s: done, %d rows", key, count)

                    except Exception as exc:
                        logger.warning("MAG %s: %s", key, exc)
                        total_errors += 1

                # 抓完一天后持久化回溯游标：撞 600s 单源超时时，下轮从断点续跑而非从头重来
                _set_backfill_cursor(conn, _parse_ddmmyyyy(today_str))

    finally:
        try:
            _last = get_last_date(conn, "mag_precios_categoria", "fecha")
            record_fetch_meta(conn, "argentina_mag", last_date=_last, row_count=total_inserted)
        except Exception as _e:
            logger.warning(
                "Swallowed exception (non-fatal, observability added): %s",
                _e, exc_info=True,
            )
        conn.close()

    logger.info(
        "MAG fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted,
        total_skipped,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# URL 构建
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _build_url_params(src: dict, today_str: str) -> tuple[str, dict[str, str]]:
    """根据数据源配置构建 URL 和查询参数。

    Args:
        src: 数据源配置 dict
        today_str: 今天日期 DD/MM/YYYY

    Returns:
        (url, params) 元组
    """
    dll = src["dll"]
    endpoint = src["endpoint"]
    date_mode = src["date_params"]

    url = f"{MAG_BASE_URL}/dll/{dll}/{endpoint}"

    params: dict[str, str] = {}
    if date_mode == "txtFechaIni_txtFechaFin":
        params["txtFechaIni"] = today_str
        params["txtFechaFin"] = today_str
    elif date_mode == "txtFecha":
        params["txtFecha"] = today_str

    return url, params


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 页面下载
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def _fetch_page(
    session: aiohttp.ClientSession,
    url: str,
    params: dict[str, str],
    table_name: str,
) -> str:
    """下载页面 HTML（含重试）。

    MAG 网站使用 Latin-1 (ISO-8859-1) 编码，需手动解码。

    Args:
        session: aiohttp session
        url: 目标 URL
        params: 查询参数
        table_name: 表名（用于日志）

    Returns:
        HTML 文本 (UTF-8)

    Raises:
        RuntimeError: 全部重试失败
    """
    for attempt in range(HTTP_RETRIES):
        try:
            async with session.get(url, params=params) as resp:
                if resp.status == 404:
                    logger.warning(
                        "MAG %s: HTTP 404, URL may have changed: %s",
                        table_name,
                        url,
                    )
                    raise RuntimeError(f"HTTP 404 for {url}")
                if resp.status != 200:
                    raise RuntimeError(f"HTTP {resp.status}")
                # MAG 网站使用 Latin-1 编码
                raw_bytes = await resp.read()
                html_text = raw_bytes.decode("latin-1")
            return html_text
        except Exception as exc:
            if attempt == HTTP_RETRIES - 1:
                raise
            logger.warning(
                "MAG %s: retry %d/%d: %s",
                table_name,
                attempt + 1,
                HTTP_RETRIES,
                exc,
            )
            await asyncio.sleep(HTTP_DELAY)

    raise RuntimeError(f"Failed to fetch {url} after {HTTP_RETRIES} retries")


def _parse_mag_html(html_text: str, key: str, date_str: str = "") -> list[dict[str, Any]]:
    """解析 MAG HTML 页面中的表格数据。

    MAG 表格结构：2 行表头（类别 + 子类别合并单元格），数据行含小计行。
    示例表头：
      Row 0: ['Categoría', 'Precios', 'Totales', 'Prom.']
      Row 1: ['', 'Mínimo', 'Máximo', 'Promedio', 'Mediana', 'Cabezas', 'Importe', 'Kgs', 'Kgs']

    Args:
        html_text: 原始 HTML 文本
        key: 数据源 key（用于日志）
        date_str: 请求日期 DD/MM/YYYY，用于注入 fecha（当 HTML 表格中无日期列时使用）

    Returns:
        数据行列表（每行为 dict），已过滤 subtotal 行
    """
    soup = BeautifulSoup(html_text, "html.parser")
    all_rows: list[dict[str, Any]] = []

    tables = soup.find_all("table")
    if not tables:
        logger.warning("MAG %s: no <table> elements found in HTML", key)
        return all_rows

    for table in tables:
        trs = table.find_all("tr")
        if len(trs) < 3:
            continue

        # MAG 表格通常有 2-3 行表头（合并单元格）
        # 找到真正的表头起始行：第一行全部由 <th> 或包含类别关键词的行
        header_start = -1
        for i, tr in enumerate(trs):
            ths = tr.find_all("th")
            if ths:
                # 有 <th> 标签的行是表头 — 但需要检查是否混入了数据行
                # (novillitos_401 的表头行混入了数据值)
                header_start = i
                break

        if header_start < 0:
            # 回退：查找包含类别关键词的行
            for i, tr in enumerate(trs):
                cells = tr.find_all(["td", "th"])
                cell_text = " ".join(c.get_text(strip=True) for c in cells)
                if any(kw in cell_text for kw in ("Categor", "Fecha", "Período", "Provincia", "Consignatario")):
                    # 确保该行主要是文本而非数据（数据行通常有很多数字）
                    numeric_count = sum(1 for c in cells if _try_parse_number_ar(c.get_text(strip=True)) is not None)
                    if numeric_count < len(cells) * 0.5:  # 数字少于一半
                        header_start = i
                        break

        if header_start < 0:
            continue

        # 预处理：检测 header row 是否混入了数据（如 novillitos_401）
        # 如果是，调整 header_start 到下一个有效的子表头行
        header_start = _split_mixed_header_data(trs, header_start)

        # 收集表头（可能跨 2 行，使用第二行作为最终列名）
        headers = _extract_mag_headers(trs, header_start)

        if not headers:
            continue

        # 数据行从表头后开始
        # 计算实际表头行数：header_start + subheader rows
        data_start = header_start + 1
        while data_start < len(trs) and _is_subheader_row(trs[data_start]):
            data_start += 1

        for tr in trs[data_start:]:
            cells = tr.find_all(["td", "th"])
            if not cells:
                continue

            # 检查是否全空行
            cell_texts = [c.get_text(strip=True) for c in cells]
            if not any(t for t in cell_texts):
                continue

            row: dict[str, Any] = {}
            es_subtotal = False

            for idx, cell in enumerate(cells):
                val = cell.get_text(strip=True)

                # 跳过空值和占位符
                if val in ("-", "", ".", "N/A", "n/a", "s/d", "S/D", "&nbsp;", "\xa0"):
                    continue

                # 检测小计行（含 ------- 或 Totales/Total 等关键词）
                if "---" in val:
                    es_subtotal = True
                if val.lower() in ("totales", "total", "totals"):
                    es_subtotal = True

                # 确定列名
                if idx < len(headers):
                    col_name = headers[idx]
                else:
                    col_name = f"col_{idx}"

                # 尝试转为数值
                num_val = _try_parse_number_ar(val)
                if num_val is not None:
                    row[col_name] = num_val
                else:
                    row[col_name] = val

            if row:
                if es_subtotal:
                    # 跳过小计行（Totales），不纳入数据
                    continue
                # 添加 fecha 列
                _inject_fecha(row, key, date_str)
                all_rows.append(row)

    logger.info("MAG %s: parsed %d rows from %d tables", key, len(all_rows), len(tables))
    return all_rows


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 端点8 专用解析：按委托商入场（haciinfo000006）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def _collect_consignatario(
    session: aiohttp.ClientSession,
    src: dict,
    date_str: str,
) -> list[dict[str, Any]]:
    """按委托商循环采集 haciinfo000006（ENTRADA POR CONSIGNATARIO）。

    该端点需 LisConsignatario 参数（下拉框字段名，非 consignatario），
    每个委托商返回一份报表，取 Totales 汇总行作为该委托商当日入场头数。
    """
    url = f"{MAG_BASE_URL}/dll/{src['dll']}/{src['endpoint']}"
    rows: list[dict[str, Any]] = []
    for code, name in CONSIGNATARIOS:
        params = {"txtFecha": date_str, "LisConsignatario": str(code)}
        try:
            html_text = await _fetch_page(session, url, params, f"{src['key']}:{code}")
        except Exception as exc:
            logger.warning("MAG consignatario %s/%s: %s", code, name, exc)
            continue
        parsed = _parse_consignatario_totales(html_text, date_str, code, name)
        if parsed:
            rows.append(parsed)
        else:
            logger.warning("MAG consignatario %s/%s: no data parsed", code, name)
    logger.info("MAG %s: collected %d consignatario rows", src["key"], len(rows))
    return rows


def _parse_consignatario_totales(
    html_text: str,
    date_str: str,
    code: str,
    name: str,
) -> dict[str, Any] | None:
    """解析单个委托商的"按委托商入场"报表，提取 Totales 汇总行。

    报表表格列：Remitente / Localidad / Prv. / En Pie / Muertos / Caidos / Total。
    每个委托商报表末尾有 Totales 行，汇总该委托商当日入场头数。
    """
    soup = BeautifulSoup(html_text, "html.parser")
    for table in soup.find_all("table"):
        trs = table.find_all("tr")
        if not trs:
            continue
        head = [c.get_text(strip=True) for c in trs[0].find_all(["td", "th"])]
        if "Remitente" in head and "En Pie" in head:
            for tr in trs:
                cells = [c.get_text(strip=True) for c in tr.find_all(["td", "th"])]
                if cells and cells[0].strip().lower().startswith("totales"):

                    def _num(i: int) -> float:
                        v = cells[i] if i < len(cells) else ""
                        return _try_parse_number_ar(v) or 0.0

                    return {
                        "fecha": _normalize_date(date_str),
                        "consignatario_code": str(code),
                        "consignatario_name": name,
                        "en_pie": _num(3),
                        "muertos": _num(4),
                        "caidos": _num(5),
                        "total": _num(6),
                    }
            # 有数据表但无 Totales 行（理论上不应发生）
            return None
    return None


def _is_subheader_row(tr) -> bool:
    """检查是否是子表头行。

    判断标准：
    1. 包含 <th> 标签
    2. 或包含子列名关键词（Mínimo, Máximo, Promedio, Cabezas 等）
    3. 或数字少于一半（表头行主要是文本）
    """
    cells = tr.find_all(["td", "th"])
    if not cells:
        return False

    # 如果有 <th>，很可能是表头
    if tr.find("th"):
        return True

    cell_texts = [c.get_text(strip=True).lower() for c in cells]
    combined = " ".join(cell_texts)
    subheader_keywords = [
        "mínimo",
        "maximo",
        "máximo",
        "promedio",
        "mediana",
        "cabezas",
        "importe",
        "kgs",
        "precios",
        "totales",
        "categoría",
        "categoria",
        "raza",
        "cotas",
        "provincia",
        "p r e c i o s",
        "mín",
        "máx",
        "prom",
        "med",
    ]
    if any(kw in combined for kw in subheader_keywords):
        # 确保不是数据行（表头行的数字少于一半）
        numeric_count = sum(1 for t in cell_texts if t and _try_parse_number_ar(t) is not None)
        if numeric_count < len(cell_texts) * 0.3:
            return True

    return False


def _split_mixed_header_data(trs, header_start: int) -> int:
    """检测表头行是否混入了数据，如果是则调整 header_start。

    某些端点（如 novillitos_401）的表头行同时包含列名和数据值，
    且数据行的 <td> 与表头行的 <td> 共享 DOM 对象（修改一个会影响另一个）。

    策略：如果检测到 header_start 行有大量数值单元格，
    跳过该行，返回下一个有效的 header 起始行。

    Returns:
        调整后的 header_start（可能不变）
    """
    tr = trs[header_start]
    cells = tr.find_all(["td", "th"])
    if not cells:
        return header_start

    cell_texts = [c.get_text(strip=True) for c in cells]
    numeric_count = sum(1 for t in cell_texts if _try_parse_number_ar(t) is not None)

    # 如果超过 25% 的单元格是数值，认为是混合行，跳过
    if numeric_count >= max(len(cell_texts) * 0.25, 3):
        # 查找下一个有效的表头行
        for i in range(header_start + 1, min(header_start + 4, len(trs))):
            if _is_subheader_row(trs[i]):
                return i
        # 如果找不到子表头行，返回原 header_start
        return header_start

    return header_start


def _collapse_doubled_prefix(cleaned: str) -> str:
    """消除混合表头重复父级导致的列名翻倍（#novillitos_401 乱码根因之一）。

    上游旧格式把 'Precios' 逐字符拆开成 'P r e c i o s'，若父表头被解析两次，
    会生成 'p_r_e_c_i_o_s_p_r_e_c_i_o_s_prom'。此函数折叠掉"由单字符 token 组成的重复前缀"，
    得到稳定列名 'p_r_e_c_i_o_s_prom'。

    仅当重复段由单字符 token（如 p/r/e/c/i/o/s）组成时才折叠，绝不误伤正常列名
    （如 'total_cabezas'、'p_r_e_c_i_o_s_máximo' 都不会被折叠）。
    """
    parts = cleaned.split("_")
    n = len(parts)
    for length in range(1, n // 2 + 1):
        seg = parts[:length]
        if seg == parts[length : 2 * length] and all(len(tok) == 1 for tok in seg):
            return "_".join(parts[length:])
    return cleaned


def _strip_cotas_prefix(cleaned: str) -> str:
    """剥离 'cotas_' 前缀（#cotas 残留缺口，2026-09-07 后披露）。

    上游曾把 'cotas_p_r_e_c_i_o_s_máximo' 这类带 'cotas_' 前缀的列名写入表头，
    该前缀会阻断 _canonical_mag_price_header 对 'p_r_e_c_i_o_s*' 的规范映射，
    导致列名无法收敛到库内稳定列。仅当剩余部分形如 'p_r_e_c_i_o_s*' 时剥离，
    避免误伤其它 'cotas_' 普通列（如 'cotas_otra_col' 保持原样）。
    """
    if cleaned.startswith("cotas_p_r_e_c_i_o_s"):
        return cleaned[len("cotas_"):]
    return cleaned


# 稳定化 novillitos_401 等"混合表头"价格列名：无论上游子表头写 Máx/Máximo/Max，
# 统一映射为库内已有的干净列名，避免 schema 漂移把数据拆到新列
# （#novillitos_401 乱码列根因之二：Máx/Máximo 措辞差异会 ALTER 出新列、割裂历史数据）。
# 仅作用于以 'p_r_e_c_i_o_s' 开头的列（novillitos_401 等专属），不影响其它 MAG 表。
_MAG_NOVILLITOS_CANONICAL: dict[str, str] = {
    "prom": "p_r_e_c_i_o_s_prom",
    "máx": "p_r_e_c_i_o_s_máximo",
    "max": "p_r_e_c_i_o_s_máximo",
    "mín": "p_r_e_c_i_o_s_mínimo",
    "min": "p_r_e_c_i_o_s_mínimo",
    "med": "p_r_e_c_i_o_s_med",
}


def _canonical_mag_price_header(cleaned: str) -> str:
    """将 'p_r_e_c_i_o_s_*' 价格列名规范到库内稳定列名（幂等）。"""
    if not cleaned.startswith("p_r_e_c_i_o_s"):
        return cleaned
    for needle, canonical in _MAG_NOVILLITOS_CANONICAL.items():
        if needle in cleaned:
            return canonical
    return cleaned


def _extract_mag_headers(trs, header_start: int) -> list[str]:
    """从 MAG 表格提取最终列名。

    MAG 表格有 2-3 行表头（合并单元格）。
    策略：收集所有表头行直到数据行，取最后一行的列名。
    如果前面行有 colspan > 1，则展开后合并到最终列名中。

    过滤规则：跳过只包含日期筛选控件标签的行
    （如 "Fecha Inicial" / "Fecha Final" / "Tipo" 选择器行）。
    """
    # 找到所有表头行
    header_rows: list[list[tuple[str, int]]] = []
    idx = header_start
    while idx < len(trs):
        if idx > header_start and not _is_subheader_row(trs[idx]):
            break
        cells = trs[idx].find_all(["td", "th"])
        row_data: list[tuple[str, int]] = []
        for c in cells:
            name = c.get_text(strip=True)
            colspan = int(c.get("colspan", 1))
            row_data.append((name, colspan))

        # 跳过元数据/筛选器行：只包含 "Fecha Inicial", "Fecha Final", "Tipo" 等
        combined = " ".join(name for name, _ in row_data)
        metadata_keywords = ("Fecha Inicial", "Fecha Final", "Tipo TODOS")
        if any(kw in combined for kw in metadata_keywords) and len(row_data) <= 4:
            idx += 1
            continue

        header_rows.append(row_data)
        idx += 1

    if not header_rows:
        return []

    # 确定数据行的实际列数：使用最后一行表头的列数（按 colspan 展开）
    last_row = header_rows[-1]
    total_cols = sum(colspan for _, colspan in last_row)

    # 从最后一行的列名开始
    final_headers: list[str] = []
    for name, colspan in last_row:
        for _ in range(colspan):
            final_headers.append(name)

    # 如果有父表头行，向上合并
    for parent_row in reversed(header_rows[:-1]):
        # 展开 parent
        expanded: list[str] = []
        for name, colspan in parent_row:
            for _ in range(colspan):
                expanded.append(name)
        # 填充到总列数
        while len(expanded) < total_cols:
            expanded.append(expanded[-1] if expanded else "")

        # 合并
        for i in range(min(len(final_headers), len(expanded))):
            parent = expanded[i]
            child = final_headers[i]
            # 跳过重复的父表头（如 parent="Fecha", child="Fecha"）
            if parent and child and parent.lower() != child.lower():
                # 也跳过 parent 是 child 一部分的情况（如 parent="P r e c i o s", child="Precios_Máximo"）
                parent_clean = parent.lower().replace(" ", "_")
                child_clean = child.lower().replace(" ", "_")
                if parent_clean != child_clean and parent_clean not in child_clean:
                    final_headers[i] = f"{parent}_{child}"
                else:
                    final_headers[i] = child
            elif child:
                final_headers[i] = child
            elif parent:
                final_headers[i] = parent

    # 硬化：折叠混合表头重复父级产生的翻倍列名（如 p_r_e_c_i_o_s_p_r_e_c_i_o_s_prom），
    # 再规范到库内稳定列名（如 p_r_e_c_i_o_s_prom / p_r_e_c_i_o_s_máximo）。
    return [
        _canonical_mag_price_header(
            _collapse_doubled_prefix(_strip_cotas_prefix(_clean_col_name(h)))
        )
        for h in final_headers
    ]


def _inject_fecha(row: dict[str, Any], key: str, date_str: str = "") -> None:
    """为数据行注入 fecha 字段（从页面数据推断日期）。

    优先查找 fecha/periodo 列，若无则使用 date_str（请求参数中的日期）。

    Args:
        row: 数据行 dict
        key: 数据源 key
        date_str: 请求日期 DD/MM/YYYY（从 URL 参数传入）
    """
    # 如果已有 fecha 列，先检查是否是有效日期
    if "fecha" in row:
        normalized = _normalize_date(str(row["fecha"]))
        # 检测非日期文本（如 "Totales", "Consignatario" 等）
        if re.match(r"^\d{4}-\d{2}-\d{2}$", normalized):
            row["fecha"] = normalized
            return
        # fecha 列的值不是有效日期，用 date_str 覆盖
        if date_str:
            row["fecha"] = _normalize_date(date_str)
            return
        row["fecha"] = datetime.now().strftime("%Y-%m-%d")
        return

    # 尝试从 periodo 推断
    if "periodo" in row:
        normalized = _normalize_date(str(row["periodo"]))
        if re.match(r"^\d{4}-\d{2}-\d{2}$", normalized):
            row["fecha"] = normalized
            return

    # 尝试从其他日期列推断
    for date_col in ("fecha_", "date", "dia"):
        if date_col in row:
            normalized = _normalize_date(str(row[date_col]))
            if re.match(r"^\d{4}-\d{2}-\d{2}$", normalized):
                row["fecha"] = normalized
                return

    # 使用请求参数中的日期
    if date_str:
        row["fecha"] = _normalize_date(date_str)
        return

    # 最后回退：用当天日期
    row["fecha"] = datetime.now().strftime("%Y-%m-%d")


def _extract_last_date(rows: list[dict[str, Any]]) -> str | None:
    """从解析后的数据行中提取最新日期。"""
    if not rows:
        return None
    for date_col in ("fecha", "period", "date", "periodo", "mes", "ano"):
        if date_col in rows[-1]:
            val = rows[-1][date_col]
            return str(val) if val is not None else None
    return None


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 数值清洗
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _try_parse_number_ar(val: str) -> float | None:
    """尝试将阿根廷格式的字符串转为浮点数。

    处理格式：
      - $9.222.323.950,00 → 9222323950.00
      - 1.234,56 → 1234.56
      - -1.234,56 → -1234.56
      - 12,5% → 12.5

    注意：MAG 网站的数值可能包含 $ 前缀。
    """
    if not val or not isinstance(val, str):
        return None

    cleaned = val.strip()

    # 去除 $ 符号
    if cleaned.startswith("$"):
        cleaned = cleaned[1:].strip()

    # 处理百分比
    if cleaned.endswith("%"):
        cleaned = cleaned[:-1].strip()
        try:
            return float(cleaned.replace(".", "").replace(",", "."))
        except ValueError:
            return None

    # 阿根廷格式：千分位用 . ，小数点用 ,
    # 匹配模式：可选的负号 + 数字(可能有千分位点) + 可选的小数部分(逗号+数字)
    if re.match(r"^-?\d{1,3}(\.\d{3})*(,\d+)?$", cleaned):
        cleaned = cleaned.replace(".", "").replace(",", ".")
        try:
            return float(cleaned)
        except ValueError:
            return None

    # 纯数字（无千分位）
    try:
        return float(cleaned.replace(",", "."))
    except ValueError:
        return None


def _clean_col_name(name: str) -> str:
    """清理列名：去除特殊字符、空白，转为小写 snake_case。"""
    name = name.strip()
    # 替换特殊字符为下划线
    name = re.sub(r"[^\w\u4e00-\u9fff]+", "_", name)
    # 合并连续下划线
    name = re.sub(r"_+", "_", name)
    name = name.strip("_")
    # 转小写
    name = name.lower()
    return name or "col"


def _normalize_date(date_str: str) -> str:
    """将各种日期格式统一为 YYYY-MM-DD。

    支持格式：
      - DD/MM/YYYY (阿根廷格式)
      - YYYY-MM-DD
      - YYYYMMDD
      - Vi DD/MM/YYYY (西班牙语星期前缀)
    """
    date_str = date_str.strip()
    # 去除非断空格
    date_str = date_str.replace("\xa0", " ")

    # 已经是 YYYY-MM-DD
    if re.match(r"^\d{4}-\d{2}-\d{2}$", date_str):
        return date_str

    # 带星期前缀：Vi 24/07/2026 → 去掉前缀
    date_str = re.sub(r"^[A-Za-z]{2,3}\s+", "", date_str)

    # DD/MM/YYYY
    m = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})$", date_str)
    if m:
        day, month, year = m.group(1), m.group(2), m.group(3)
        return f"{year}-{month.zfill(2)}-{day.zfill(2)}"

    # YYYYMMDD
    m = re.match(r"^(\d{4})(\d{2})(\d{2})$", date_str)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"

    # 无法识别，原样返回
    return date_str


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 数据库操作
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _union_sample(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """合并所有数据行的列键（取首个非 None 值作为类型代表），供 _ensure_table_dynamic 建表/补列。

    必须用并集而非 rows[0]：源表某些列（如 mag_movimientos 的 'total'）仅出现在
    后续行，若只取首行样本会导致 ALTER 补列漏掉该列，后续行 INSERT 报 no column。
    """
    union: dict[str, Any] = {}
    for r in rows:
        for k, v in r.items():
            if k not in union or union[k] is None:
                union[k] = v
    return union


def _ensure_table_dynamic(conn, table_name: str, sample: dict) -> None:
    """基于样本数据动态建表；表已存在时补齐缺失列（schema 漂移容错）。

    源站 HTML 表头会随版本微变（如父表头 "P r e c i o s" 逐字母空格被
    _clean_col_name 转为 p_r_e_c_i_o_s_máximo），旧表缺少新列会导致 INSERT
    报 "no column" 静默失败。此处对表已存在的情况执行 ALTER TABLE ADD COLUMN，
    保证动态 schema 漂移时历史表能自动补齐列、不丢数据。
    """
    cursor = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (table_name,),
    )
    row = cursor.fetchone()

    if row is None:
        # 首次建表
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
        return

    # 表已存在：补齐 sample 中出现、但表中缺失的列（schema 漂移容错）
    existing = {r[1] for r in conn.execute(f'PRAGMA table_info("{table_name}")')}
    # 兼容历史存量表：若缺 row_hash 列则补列 + 唯一索引（_insert_rows 幂等依赖，
    # 参照 uruguay _ensure_panel_table 做法；2026-08-25 全库核查：当前 mag_* 表均已有
    # row_hash 主键，此项为防御性兜底，防止旧表在 INSERT OR IGNORE 时报 no column）。
    if "row_hash" not in existing:
        conn.execute(f'ALTER TABLE "{table_name}" ADD COLUMN row_hash TEXT')
        conn.execute(
            f'CREATE UNIQUE INDEX IF NOT EXISTS "idx_{table_name}_row_hash" '
            f'ON "{table_name}" ("row_hash")'
        )
        existing.add("row_hash")
        logger.info("MAG %s: added row_hash column + unique index for legacy table", table_name)
    added = []
    for key, val in sample.items():
        col_name = _clean_col_name(key)
        if col_name in ("index", "level_0", "row_hash") or col_name in existing:
            continue
        col_type = "REAL" if isinstance(val, (int, float)) else "TEXT"
        try:
            conn.execute(f'ALTER TABLE "{table_name}" ADD COLUMN "{col_name}" {col_type}')
            added.append(col_name)
            existing.add(col_name)
        except Exception as exc:  # 极端情况（列名非法等）跳过，避免阻塞整批
            logger.warning("MAG %s: cannot ADD COLUMN %s: %s", table_name, col_name, exc)
    if added:
        logger.info("MAG %s: schema drift handled, added columns %s", table_name, added)
    conn.commit()


def _insert_rows(conn, table: str, rows: list[dict]) -> int:
    """批量插入行（含 row_hash 去重）。"""
    count = 0
    for row in rows:
        stable = str(sorted(row.items()))
        rh = hashlib.md5(stable.encode("utf-8")).hexdigest()
        row["row_hash"] = rh

        cols = [_safe_identifier(c) for c in row.keys() if c not in ("index", "level_0")]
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
            # 提升为 warning：之前用 debug 导致 "no column" 等 INSERT 失败被完全静默吞掉，
            # 表现为 parsed N 行却 done 0 行，难以发现。现在显式暴露失败的表与列。
            logger.warning(
                "MAG insert failed on %s (cols=%s): %s",
                table,
                cols,
                exc,
            )

    conn.commit()
    return count
