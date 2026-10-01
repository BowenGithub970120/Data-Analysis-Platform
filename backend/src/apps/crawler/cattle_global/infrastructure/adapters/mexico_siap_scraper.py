"""墨西哥 SIAP 实时抓取器（xajax 逆向）。

SIAP「Anuario Estadístico de la Producción Ganadera」(cierre_pecuario) 是一个老式
xajax 应用，没有公开 REST API。本模块逆向其真实调用链，按年拉取牛(Bovino)屠宰
年度汇总 Excel，并写入 ``mexico_slaughter``。

调用链（已实测可用）：
  1. GET  cierre_pecuario/                       -> 取得 PHPSESSID
  2. POST cierre_pecuario/  xajax=reporte(...)   -> 服务端写会话(TablaExcel)
  3. GET  cierre_pecuario/Clases/reporte.php     -> 返回 Cierre.xls(HTML-table 格式)

返回 Excel 列（已实测）：
  Producto/Especie | Producción(toneladas) | Precio(pesos/kg) |
  Valor de la Producción | Animales sacrificados | Peso(kilogramos)

激活方式：
  设置环境变量 ``MEXICO_SIAP_LIVE=1`` 即走实时抓取（覆盖本地文件 gated 路径）。
  未设置则本模块被 fetch_mexico 跳过，仍走 MEXICO_SIAP_DATA_URL/DIR 本地文件。

注意：nube.agricultura.gob.mx 为旧 PHP 站点，偶发会话/TLS 抖动，故每年限时重试。
经代理（``PROXY_HTTP``/``PROXY_HTTPS``，同 StatCan/yfinance 源）可正常抓取，实测
2012–2025 全量年度数据均可获取。

治理说明（2026-09-10 修复）：此前 ``ON CONFLICT(date,state,species,category,source)``
与生产库实际 4 列唯一约束不符导致全部 INSERT 失败（误判为不可达）。已修复：
  - 抓取前显式 ``CREATE UNIQUE INDEX IF NOT EXISTS uq_mexico_slaughter_full`` 补齐 5 列唯一键；
  - 设 ``MEXICO_SIAP_LIVE=1`` 即真实写入（已验证）``source='SIAP'`` 年度行。
``mexico_slaughter`` 中 SIAP 真实行与历史 ``source='FAOSTAT'`` 占位行靠 source 列区分，
真实数据就位后占位行应清理（DELETE FROM mexico_slaughter WHERE source='FAOSTAT'）。
"""

from __future__ import annotations

import asyncio
import logging
import os
import sqlite3
from html.parser import HTMLParser
from typing import Any

import aiohttp

from backend.src.shared.core.ssrf import guarded_session
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import (
    request_fallback,
)

logger = logging.getLogger(__name__)

# ── 端点与固定参数（实测）──────────────────────────────────────────────────
_SIAP_DIR = "https://nube.agricultura.gob.mx/cierre_pecuario/"
_SIAP_REPORTE = _SIAP_DIR + "Clases/reporte.php"

# xajax_reporte(anio, cveEspecie, cveEstado, cveDistrito, cveMunicipio, tiporepo,
#               idclasificacion) —— cveEspecie=12100(Bovino), cveEstado=0(全国)
_XAJAX_REPORTE_TMPL = (
    "xajax=reporte&xajaxargs[]={year}&xajaxargs[]=12100&xajaxargs[]=0"
    "&xajaxargs[]=0&xajaxargs[]=0&xajaxargs[]=1&xajaxargs[]=1000101&xajaxr=0.7"
)

_BOVINO = "bovino"
_AVAILABLE_YEARS = [str(y) for y in range(2012, 2026)]  # 2012..2025

_HEADERS = {"User-Agent": "Mozilla/5.0"}
_XAJAX_HEADERS = {
    **_HEADERS,
    "Content-Type": "application/x-www-form-urlencoded",
    "X-Requested-With": "XMLHttpRequest",
}

_SLAUGHTER_DDL: str = """
CREATE TABLE IF NOT EXISTS mexico_slaughter (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT '',
    species TEXT NOT NULL DEFAULT 'Cattle',
    category TEXT NOT NULL DEFAULT '',
    head_count INTEGER DEFAULT 0,
    carcass_weight_kg REAL,
    unit TEXT NOT NULL DEFAULT 'HEAD',
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    source TEXT NOT NULL DEFAULT 'FAOSTAT',
    UNIQUE(date, state, species, category, source)
)
"""


def _num(raw: Any) -> float | None:
    """解析墨西哥数字格式：逗号千分位 + 点小数（如 4,143,801.045）。"""
    if raw is None:
        return None
    s = str(raw).strip().replace(",", "")
    if s in ("", "-", "N/D", "NA", "n/d"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


class _TableParser(HTMLParser):
    """极简 HTML-table 提取器（兼容 SIAP 的 HTML 格式 .xls）。"""

    def __init__(self) -> None:
        super().__init__()
        self.tables: list[list[list[str]]] = []
        self._cur: list[list[str]] | None = None
        self._row: list[str] | None = None
        self._cell = False
        self._buf = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "table":
            self._cur = []
        elif tag == "tr":
            self._row = []
        elif tag in ("td", "th"):
            self._cell = True
            self._buf = ""

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th"):
            if self._row is not None:
                self._row.append(self._buf.strip())
            self._cell = False
        elif tag == "tr":
            if self._cur is not None and self._row is not None:
                self._cur.append(self._row)
            self._row = None
        elif tag == "table":
            if self._cur is not None:
                self.tables.append(self._cur)
            self._cur = None

    def handle_data(self, data: str) -> None:
        if self._cell:
            self._buf += data


def _extract_bovino(html: str) -> tuple[float | None, float | None]:
    """从 Excel HTML 提取全国 Bovino 行的 (屠宰头数, 胴体重kg)。

    表内可能有多个 Bovino 行（如「Ganado en pie」与「Sacrificio」分区），
    这里取首个非空值：head<-Animales sacrificados 列，weight<-Peso 列。
    """
    parser = _TableParser()
    parser.feed(html)
    head: float | None = None
    weight: float | None = None
    for tb in parser.tables:
        for row in tb:
            cells = [c.strip() for c in row]
            if not cells:
                continue
            if cells[0].lower() == _BOVINO and len(cells) >= 6:
                s = _num(cells[4])  # Animales sacrificados
                p = _num(cells[5])  # Peso(kilogramos)
                if s is not None:
                    head = s
                if p is not None:
                    weight = p
    return head, weight


def _ssl_param() -> Any:
    """TLS 校验策略：默认校验证书；企业 TLS 拦截代理场景设
    ``SIAP_SKIP_SSL_VERIFY=1`` 关闭（仅用于受限网络，非生产默认）。"""
    return False if os.environ.get("SIAP_SKIP_SSL_VERIFY") else None


async def _fetch_year(session: aiohttp.ClientSession, year: str, proxy: str | None) -> bytes | None:
    """完整 xajax 流程拉取某年 Excel，带重试。成功返回字节，否则 None。"""
    body = _XAJAX_REPORTE_TMPL.format(year=year)
    ssl_p = _ssl_param()
    for attempt in range(6):
        try:
            async with request_fallback(session, "GET", _SIAP_DIR, proxy_url=proxy, headers=_HEADERS, ssl=ssl_p) as r:
                await r.read()  # 建立会话/PHPSESSID
            async with request_fallback(
                session, "POST", _SIAP_DIR, proxy_url=proxy, data=body, headers=_XAJAX_HEADERS, ssl=ssl_p
            ) as r:
                await r.read()  # 写会话 TablaExcel
            async with request_fallback(
                session, "GET", _SIAP_REPORTE, proxy_url=proxy, headers=_HEADERS, ssl=ssl_p
            ) as r:
                data = await r.read()
                cd = r.headers.get("Content-Disposition", "")
                if len(data) > 5000 and "Cierre.xls" in cd:
                    return data
                logger.debug("SIAP %s: 非目标响应 len=%d cd=%r", year, len(data), cd)
        except Exception as exc:  # noqa: BLE001
            logger.debug("SIAP %s attempt %d error: %s", year, attempt, exc)
        await asyncio.sleep(2)
    return None


async def fetch_mexico_siap_live(source_db_path: str, full_refresh: bool = False) -> tuple[int, int, int]:
    """实时抓取 SIAP 牛屠宰数据写入 mexico_slaughter。

    返回 (inserted, updated, skipped, errors)。未设置 MEXICO_SIAP_LIVE 时返回 (0,0,0,0)（gated 跳过）。
    inserted=本次新写入行数；updated=因唯一键命中做幂等覆盖(upsert)的行数；
    skipped=并发下唯一键命中且 DO UPDATE 未生效的行数（数据不丢）；errors=抓取/解析失败行数。
    """
    if not os.environ.get("MEXICO_SIAP_LIVE"):
        logger.info("Mexico SIAP live: MEXICO_SIAP_LIVE 未设置 -> gated 跳过")
        return (0, 0, 0, 0)

    # 经 VPN 代理访问（PROXY_HTTP/PROXY_HTTPS，与 StatCan/yfinance 同源）。
    # nube.agricultura.gob.mx 为旧 PHP 站点，直连常被 TLS 握手超时拦截；
    # 配置代理后可在可达网络下真实抓取。未配置代理则直连。
    from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import (
        get_yfinance_proxy,
    )

    proxy = get_yfinance_proxy()

    inserted = updated = skipped = errors = 0
    conn = sqlite3.connect(source_db_path)
    try:
        conn.execute(_SLAUGHTER_DDL)
        # 自修复：生产库可能由旧版 4 列 UNIQUE(date,state,species,category) DDL 创建，
        # 而 INSERT 用 ON CONFLICT(date,state,species,category,source)。显式补齐 5 列唯一
        # 索引，使 SIAP(source='SIAP') 与 FAOSTAT(source='FAOSTAT') 同键可区分共存，
        # 也避免 "ON CONFLICT clause does not match any UNIQUE constraint" 报错。
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_mexico_slaughter_full "
            "ON mexico_slaughter(date, state, species, category, source)"
        )
        conn.commit()
        timeout = aiohttp.ClientTimeout(total=60)
        async with guarded_session(timeout=timeout) as session:
            for year in _AVAILABLE_YEARS:
                data = await _fetch_year(session, year, proxy)
                if not data:
                    errors += 1
                    logger.warning("Mexico SIAP: %s 拉取失败（0 行）", year)
                    continue
                try:
                    html = data.decode("iso-8859-1", "ignore")
                except Exception:
                    html = data.decode("utf-8", "ignore")
                head, weight = _extract_bovino(html)
                if head is None and weight is None:
                    errors += 1
                    logger.warning("Mexico SIAP: %s 未解析出 Bovino 行", year)
                    continue
                try:
                    _key = (f"{year}-01-01", "", "Cattle", "All")
                    _exists = conn.execute(
                        "SELECT 1 FROM mexico_slaughter "
                        "WHERE date=? AND state=? AND species=? AND category=? AND source='SIAP'",
                        _key,
                    ).fetchone()
                    conn.execute(
                        "INSERT INTO mexico_slaughter "
                        "(date, state, species, category, head_count, "
                        "carcass_weight_kg, unit, source) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
                        "ON CONFLICT(date, state, species, category, source) DO UPDATE SET "
                        "head_count=excluded.head_count, "
                        "carcass_weight_kg=excluded.carcass_weight_kg, "
                        "unit=excluded.unit, source=excluded.source, "
                        "inserted_at=datetime('now')",
                        (
                            f"{year}-01-01",
                            "",  # 全国汇总
                            "Cattle",
                            "All",
                            int(head) if head is not None else 0,
                            weight,
                            "HEAD",
                            "SIAP",
                        ),
                    )
                    if _exists:
                        updated += 1
                    else:
                        inserted += 1
                except sqlite3.IntegrityError:
                    # 极端并发下唯一键命中且 DO UPDATE 未生效：计为 skipped，数据不丢
                    skipped += 1
                except Exception as exc:  # noqa: BLE001
                    logger.debug("Mexico SIAP insert %s error: %s", year, exc)
                    errors += 1
                # 按年提交：代理抖动/超时只影响后续年份，已落库年份不回滚
                conn.commit()
            conn.commit()
    finally:
        conn.close()

    logger.info(
        "Mexico SIAP live 完成: inserted=%d updated=%d skipped=%d errors=%d",
        inserted,
        updated,
        skipped,
        errors,
    )
    return (inserted, updated, skipped, errors)
