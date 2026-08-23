"""巴西 CEPEA/ESALQ 价格采集适配器（agrobr 集成版 + 桌面 XLS 兜底）。

═══════════════════════════════════════════════════════════════════════════════
⚠️  CEPEA 数据源特殊性（必读 — 2026-08-01）
═══════════════════════════════════════════════════════════════════════════════

CEPEA 网站 (cepea.org.br) 有两层路径，访问限制不同：

1. 主指标页面 (/br/indicador/xxx.aspx)
   → agrobr 可正常访问（httpx + circuit breaker + DuckDB cache）
   → 覆盖 8 个产品（见 _CEPEA_PRODUCTS）

2. 系列数据页面 (/br/indicador/series/xxx.aspx?id=N)
   → Cloudflare JS Challenge + TLS fingerprinting 严格防护
   → 任何程序化方式（urllib/httpx/curl_cffi/Playwright/headless browser）
     均无法绕过，返回 HTTP 403
   → 唯一可用方式：人工通过浏览器打开 URL → 自动下载 XLS → 放到桌面
   → 触发 _import_desktop_cepea_xls() 桌面 XLS 兜底逻辑

═══════════════════════════════════════════════════════════════════════════════
双路径架构
═══════════════════════════════════════════════════════════════════════════════

Path A: agrobr 主路径（自动化，8 产品）
  agrobr.cepea.indicador(product_name)
    → httpx + 熔断器 + DuckDB 缓存
    → 增量 UPSERT（MAX(data) watermark）
    → cepea_precos 表

Path B: 桌面 XLS 兜底（半自动，3 类文件）
  ~/Desktop/CEPEA_*.xls（用户手动从浏览器下载）
    → xlrd 解析 → 标题行关键词匹配 _DESKTOP_XLS_MAPPINGS
    → INSERT OR REPLACE（全量幂等写入）
    → 桌面无文件则静默跳过（不报错）

═══════════════════════════════════════════════════════════════════════════════
指标覆盖矩阵
═══════════════════════════════════════════════════════════════════════════════

┌──────────────────────────────────┬──────────┬──────────────────────────┐
│ 指标                             │ 来源     │ 备注                     │
├──────────────────────────────────┼──────────┼──────────────────────────┤
│ Boi Gordo CEPEA/ESALQ            │ agrobr   │ boi_gordo                │
│ Bezerro MS Preço                 │ agrobr   │ bezerro (BRL/头)         │
│ Milho CEPEA/ESALQ                │ agrobr   │ milho                    │
│ Soja Paranaguá CEPEA/ESALQ       │ agrobr   │ soja                     │
│ Soja Paraná CEPEA/ESALQ          │ agrobr   │ soja_parana              │
│ Suíno Vivo SP CEPEA/ESALQ        │ agrobr   │ suino (仅 SP 州)         │
│ Frango Resfriado SP CEPEA/ESALQ  │ agrobr   │ frango_resfriado         │
│ Frango Congelado SP CEPEA/ESALQ  │ agrobr   │ frango_congelado         │
├──────────────────────────────────┼──────────┼──────────────────────────┤
│ Suíno Vivo MG/PR/RS/SC/SP CEPEA  │ 桌面 XLS │ id=129, 日度 5州         │
│ Carcaça Suína Especial CEPEA     │ 桌面 XLS │ id=182, 日度             │
│ Suíno Vivo Mensal MG/PR/RS/SC/SP │ 桌面 XLS │ id=124, 月度 5州         │
├──────────────────────────────────┼──────────┼──────────────────────────┤
│ Bezerro MS Peso (均重)           │ ⚠ 未覆盖 │ agrobr 无此端点          │
│ Bezerro SP Preço                 │ ⚠ 未覆盖 │ agrobr 无此端点          │
└──────────────────────────────────┴──────────┴──────────────────────────┘

═══════════════════════════════════════════════════════════════════════════════
迁移历史
═══════════════════════════════════════════════════════════════════════════════

- v1: XLS 下载（cepea.esalq.usp.br，2026-07 已失效 403）
- v2: agrobr 集成（cepea.org.br，2026-08-01 迁移）
- v3: 桌面 XLS 兜底（2026-08-01，解决 agrobr 无法覆盖的 11 个猪肉指标）

迁移自 cattle_global/src/scrape/scrape_cepea_brazil.py (330 行)。
"""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

import pandas as pd

from backend.src.apps.crawler.infrastructure.db.connection_factory import connect
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
)

logger = logging.getLogger(__name__)

SOURCE = "brazil_cepea"

# agrobr 产品名 → DB 字段映射
# agrobr.cepea 使用小写+下划线名称，数据页面使用 boi-gordo.aspx / milho.aspx / soja.aspx
_CEPEA_PRODUCTS = [
    # --- 活牛 ---
    {
        "agrobr_name": "boi_gordo",
        "db_product": "Boi Gordo CEPEA/ESALQ",
        "category": "cattle",
        "desc": "CEPEA/ESALQ 活牛价格 (BRL/@)",
    },
    # --- 小牛 ---
    {
        "agrobr_name": "bezerro",
        "db_product": "Bezerro MS Preço",
        "category": "cattle",
        "desc": "CEPEA/ESALQ 小牛价格 MS (BRL/头)",
    },
    # --- 饲料 ---
    {
        "agrobr_name": "milho",
        "db_product": "Milho CEPEA/ESALQ",
        "category": "feed",
        "desc": "CEPEA/ESALQ 玉米价格 (BRL/60kg)",
    },
    {
        "agrobr_name": "soja",
        "db_product": "Soja Paranaguá CEPEA/ESALQ",
        "category": "feed",
        "desc": "CEPEA/ESALQ 大豆 Paranaguá (BRL/60kg)",
    },
    {
        "agrobr_name": "soja_parana",
        "db_product": "Soja Paraná CEPEA/ESALQ",
        "category": "feed",
        "desc": "CEPEA/ESALQ 大豆 Paraná (BRL/60kg)",
    },
    # --- 生猪（agrobr 只返回 SP 州）---
    {
        "agrobr_name": "suino",
        "db_product": "Suíno Vivo SP CEPEA/ESALQ",
        "category": "meat",
        "desc": "CEPEA/ESALQ 生猪价格 SP (BRL/kg)",
    },
    # --- 鸡肉 ---
    {
        "agrobr_name": "frango_resfriado",
        "db_product": "Frango Resfriado SP CEPEA/ESALQ",
        "category": "meat",
        "desc": "CEPEA/ESALQ 冷藏鸡肉 SP (BRL/kg)",
    },
    {
        "agrobr_name": "frango_congelado",
        "db_product": "Frango Congelado SP CEPEA/ESALQ",
        "category": "meat",
        "desc": "CEPEA/ESALQ 冷冻鸡肉 SP (BRL/kg)",
    },
]

# B3 活牛期货 (BGI — Boi Gordo Index) 同月连续合约策略
# BGI=F 已退市，改为追踪具体合约并实现同月滚动
# 月份代码：F(1) G(2) H(3) J(4) K(5) M(6) N(7) Q(8) U(9) V(10) X(11) Z(12)
_B3_MONTH_CODES = ["F", "G", "H", "J", "K", "M", "N", "Q", "U", "V", "X", "Z"]

HTTP_TIMEOUT = 30
HTTP_RETRIES = 3


async def fetch_brazil_cepea(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 CEPEA (via agrobr) 采集价格数据并写入源 DB（增量更新）。

    策略：
    - 使用 agrobr.cepea.indicador() 获取 CEPEA 官方数据
    - agrobr 内部：httpx + 熔断器 + DuckDB 缓存 + 自动重试
    - 增量模式：查询 DB 最新日期，只插入更新的数据
    - 全量模式：agrobr 仅返回近 15 个交易日（CEPEA 页面限制），
      因此全量刷新不会覆盖历史数据

    Args:
        source_db_path: 源 DB 路径（cattle_brazil.db）
        full_refresh: 是否全量刷新（预留，agrobr 最多返回 15 天）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    total_inserted = 0
    total_errors = 0

    conn = connect(source_db_path)
    conn.execute("PRAGMA foreign_keys=ON")

    # 确保 cepea_precos 表存在（DDL 匹配实际表结构，不覆盖已有数据）
    _ensure_cepea_precos_table(conn)

    # 迁移旧表 cepea_cattle_price → cepea_precos
    _migrate_cepea_precos(conn)
    conn.commit()

    try:
        for prod in _CEPEA_PRODUCTS:
            agrobr_name = prod["agrobr_name"]
            db_product = prod["db_product"]
            desc = prod["desc"]

            # 查询 DB 中该产品的最新日期
            cur = conn.execute(
                "SELECT MAX(data) FROM cepea_precos WHERE indicador=?",
                (db_product,),
            )
            last_date_row = cur.fetchone()
            last_date = last_date_row[0] if last_date_row and last_date_row[0] else None

            logger.info("CEPEA: fetching %s (%s), DB last date=%s", agrobr_name, desc, last_date)

            try:
                # 使用 agrobr 获取最新数据（15 个交易日）
                df = await _fetch_agrobr_cepea(agrobr_name)
            except Exception as exc:
                logger.error("CEPEA %s: agrobr fetch failed: %s", agrobr_name, exc)
                total_errors += 1
                continue

            if df is None or df.empty:
                logger.warning("CEPEA %s: no data returned", agrobr_name)
                continue

            # 过滤增量数据（只保留 DB 中没有的日期）
            new_rows = []
            for _, row in df.iterrows():
                row_date = str(row["data"])[:10]
                valor = float(row["valor"])

                # 跳过 DB 中已有的日期
                if last_date and row_date <= last_date:
                    continue

                new_rows.append({
                    "data": row_date,
                    "indicador": db_product,
                    "brl_arroba": valor,
                })

            if not new_rows:
                logger.info("CEPEA %s: no new data (DB already up to %s), skip (will retry next run)", agrobr_name, last_date)
                # 不标记 completed=1 — 数据源可能还没发布新数据，下次增量再试
                continue

            # 写入 DB
            count = _insert_cepea_precos_v2(conn, new_rows)
            conn.execute(
                "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,?,datetime('now'),?)",
                (SOURCE, agrobr_name, "latest", count, max(row["data"] for row in new_rows)),
            )
            conn.commit()
            total_inserted += count
            logger.info("CEPEA %s: done, %d new rows inserted", agrobr_name, count)

            # 请求间延迟（agrobr 内部已有 rate limiter，这里做额外保护）
            await asyncio.sleep(1)

        # ━━━ 桌面 XLS 兜底：agrobr 无法覆盖的指标 ━━━
        xls_result = _import_desktop_cepea_xls(conn)
        total_inserted += xls_result["inserted"]
        total_errors += xls_result["errors"]

    finally:
        try:
            _last = get_last_date(conn, "cepea_precos", "date")
            record_fetch_meta(conn, "brazil_cepea", last_date=_last, row_count=total_inserted)
        except Exception as _e:
            logger.warning(
                "Swallowed exception (non-fatal, observability added): %s",
                _e, exc_info=True,
            )
        conn.close()

    logger.info("CEPEA fetch complete: inserted=%d, errors=%d", total_inserted, total_errors)
    return {"inserted": total_inserted, "skipped": 0, "errors": total_errors}


async def _fetch_agrobr_cepea(produto: str) -> pd.DataFrame | None:
    """通过 agrobr 获取 CEPEA 数据。

    Args:
        produto: agrobr 产品名（如 "boi_gordo", "milho", "soja"）

    Returns:
        DataFrame（列: data, produto, praca, valor, unidade, fonte, metodologia）
        或 None（获取失败时）
    """
    from agrobr import cepea

    try:
        df = await cepea.indicador(produto)
        if df is None or df.empty:
            logger.warning("agrobr %s: empty result", produto)
            return None
        return df
    except Exception as exc:
        logger.error("agrobr %s: %s", produto, exc)
        return None


def _ensure_cepea_precos_table(conn) -> None:
    """确保 cepea_precos 表存在（匹配实际 DB 表结构）。

    注意：实际 DB 表结构（由旧版爬虫创建）为：
      id INTEGER PK, indicador TEXT, data TEXT, brl_arroba REAL,
      usd_arroba REAL, brl_cabeca REAL, peso_kg REAL, scraped_at TEXT
      UNIQUE(indicador, data)

    DDL 使用 CREATE TABLE IF NOT EXISTS，不会覆盖已有表。
    """
    conn.execute("""
        CREATE TABLE IF NOT EXISTS cepea_precos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            indicador TEXT NOT NULL,
            data TEXT NOT NULL,
            brl_arroba REAL,
            usd_arroba REAL,
            brl_cabeca REAL,
            peso_kg REAL,
            scraped_at TEXT NOT NULL DEFAULT (datetime('now')),
            UNIQUE(indicador, data)
        )
    """)
    conn.commit()


def _insert_cepea_precos_v2(conn, rows: list[dict]) -> int:
    """向 cepea_precos 表插入行（UPSERT by indicador+data）。

    使用实际表结构：indicador, data, brl_arroba, scraped_at
    注意：表无 praca/unidade 列，这些信息暂不存储（可后续扩展）
    """
    count = 0
    for row in rows:
        try:
            conn.execute(
                """INSERT OR REPLACE INTO cepea_precos
                   (indicador, data, brl_arroba, scraped_at)
                   VALUES (?, ?, ?, datetime('now'))""",
                (
                    row["indicador"],
                    row["data"],
                    row["brl_arroba"],
                ),
            )
            count += 1
        except Exception:
            logger.debug("CEPEA insert skipped for row: %s", row, exc_info=True)
    conn.commit()
    return count


def _migrate_cepea_precos(conn) -> None:
    """检查 cepea_precos 是否已有数据，如为空则尝试从旧表迁移。

    注意：cepea_precos 表由旧版爬虫创建（indicador/data/brl_arroba 结构），
    DDL 中定义的 (date/product/value) 从未生效。此函数只做存在性检查。
    """
    cur = conn.execute("SELECT COUNT(*) FROM cepea_precos")
    count = cur.fetchone()[0]
    if count > 0:
        logger.debug("CEPEA migration: cepea_precos already has %d rows, skip", count)
        return

    # 尝试从旧表 cepea_cattle_price 迁移
    cur = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='cepea_cattle_price'")
    if not cur.fetchone():
        return

    try:
        conn.execute("""
            INSERT OR IGNORE INTO cepea_precos (indicador, data, brl_arroba)
            SELECT 'Boi Gordo CEPEA/ESALQ', date,
                   COALESCE(value, value_0, value_1, value_2)
            FROM cepea_cattle_price
            WHERE date IS NOT NULL
        """)
        migrated = conn.total_changes
        conn.commit()
        logger.info("CEPEA migration: %d rows from cepea_cattle_price → cepea_precos", migrated)
    except Exception as exc:
        logger.warning("CEPEA migration: %s", exc)


# ━━━ B3 活牛期货采集 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# Investing.com 期货 instrument ID（BGIc1 = B3 活牛期货连续合约 #1）
# BGIc1 = 964528 (主流近月合约), BGIc2 = 964528/下一个, BGIc3 = ...
# 连续合约会自动换月，无需手动追踪具体月份合约
_INVESTING_BGIc1_INSTRUMENT_ID = 964528
_INVESTING_API_BASE = "https://api.investing.com/api/financialdata/historical"
_INVESTING_DOMAIN = "https://www.investing.com"

# curl_cffi impersonate 列表 — Investing.com 反爬严格，必须用真实浏览器 TLS 指纹
_INVESTING_IMPERSONATE_OPTIONS = ["chrome", "safari", "firefox", "edge99", "edge101"]

# Investing.com API 单次返回上限约 5000 行，2 年数据约 500 条，单次请求足够
_INVESTING_DEFAULT_LOOKBACK_DAYS = 730  # ~2 年
_INVESTING_INCREMENTAL_LOOKBACK_DAYS = 14  # 增量模式只看最近 14 天（覆盖滚动后新数据）


def _build_investing_headers() -> dict[str, str]:
    """构造 Investing.com API 请求 headers。

    关键字段：
    - Domain-Id: www（Investing.com 强制要求）
    - Origin / Referer: 必须指向 www.investing.com
    - Sec-Fetch-*: 现代浏览器指纹
    """
    return {
        "Accept": "*/*",
        "Accept-Encoding": "gzip, deflate, br, zstd",
        "Accept-Language": "en-US,en;q=0.8",
        "Domain-Id": "www",
        "Origin": _INVESTING_DOMAIN,
        "Referer": f"{_INVESTING_DOMAIN}/",
        "Sec-Ch-Ua": '"Brave";v="137", "Chromium";v="137", "Not/A)Brand";v="24"',
        "Sec-Ch-Ua-Mobile": "?0",
        "Sec-Ch-Ua-Platform": '"Windows"',
        "Sec-Fetch-Dest": "empty",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Site": "same-site",
        "Sec-Gpc": "1",
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36"
        ),
    }


async def _fetch_investing_bgi_continuous(
    instrument_id: int = _INVESTING_BGIc1_INSTRUMENT_ID,
    start_date: str = "",
    end_date: str = "",
) -> tuple[bool, list[dict], str]:
    """从 Investing.com 拉取 BGI 连续合约历史数据。

    Args:
        instrument_id: Investing.com instrument id（默认 964528 = BGIc1）
        start_date: 起始日期 (YYYY-MM-DD)，空字符串 = 默认回溯
        end_date: 截止日期 (YYYY-MM-DD)，空字符串 = 今天

    Returns:
        (success, records, error_message)
        - success: True/False
        - records: API 返回的逐日数据列表（API 已按 ASC 排序）
        - error_message: 失败时的错误描述
    """
    from datetime import datetime as dt

    try:
        from curl_cffi.requests import AsyncSession
    except ImportError:
        return False, [], "curl_cffi not installed"

    if not end_date:
        end_date = dt.now().strftime("%Y-%m-%d")
    if not start_date:
        start_date = (
            dt.now() - pd.Timedelta(days=_INVESTING_DEFAULT_LOOKBACK_DAYS)
        ).strftime("%Y-%m-%d")

    params = {
        "start-date": start_date,
        "end-date": end_date,
        "time-frame": "Daily",
        "add-missing-rows": "false",
    }
    url = f"{_INVESTING_API_BASE}/{instrument_id}"

    # 随机选 impersonate，分散指纹特征
    impersonate = __import__("random").choice(_INVESTING_IMPERSONATE_OPTIONS)

    try:
        async with AsyncSession() as session:
            # 先访问首页获取 session cookies
            try:
                await session.get(
                    _INVESTING_DOMAIN,
                    impersonate=impersonate,
                    headers=_build_investing_headers(),
                    timeout=15,
                )
            except Exception as _e:
                logger.warning(
                    "Swallowed exception (non-fatal, observability added): %s",
                    _e, exc_info=True,
                )  # 首页失败不阻塞 API

            # 真实数据请求
            resp = await session.get(
                url,
                params=params,
                impersonate=impersonate,
                headers=_build_investing_headers(),
                timeout=30,
            )

        if resp.status_code != 200:
            return False, [], f"HTTP {resp.status_code}: {resp.text[:200]}"

        data = resp.json()
        if not isinstance(data, dict) or "data" not in data:
            return False, [], f"Unexpected response shape: keys={list(data.keys()) if isinstance(data, dict) else type(data)}"

        records = data.get("data") or []
        return True, records, ""
    except Exception as exc:
        return False, [], f"{type(exc).__name__}: {exc}"


async def fetch_brazil_b3_futures(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 Investing.com 采集 B3 活牛期货（BGIc1）连续合约日度 OHLCV 数据。

    策略（Cody 审查 #6 — BGI=F 退市 + Investing.com 替代方案）：
    - Yahoo Finance 已下架 B3 活牛期货（2026 年中起）
    - 改用 Investing.com 公开 API 的 BGIc1 连续合约
    - 连续合约自动换月：Investing.com 在主合约到期前自动切换到下一活跃合约
    - 无需手动追踪具体 BGI{G/M/Q/V/X}{yy} 月份合约

    数据字段（Investing.com 提供）：
    - open, high, low, close（settlement）, volume（contracts）
    - 缺失字段：traded_contracts, open_interest, settlement_price, previous_settlement
      → 写入时这些列保持 NULL

    写入表：cattle_brazil.db / b3_bgi_futures
    - 主键约束：UNIQUE(refdate, symbol)
    - 历史 BGI{xx} 具体合约数据保留，向后兼容

    Args:
        source_db_path: 源 DB 路径（cattle_brazil.db）
        full_refresh: 是否全量刷新（取 2 年历史）；否则增量（最近 14 天）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    from datetime import datetime as dt

    SYMBOL = "BGIc1"

    # 决定日期范围
    if full_refresh:
        end_dt = dt.now()
        start_dt = end_dt - timedelta(days=_INVESTING_DEFAULT_LOOKBACK_DAYS)
    else:
        end_dt = dt.now()
        start_dt = end_dt - timedelta(days=_INVESTING_INCREMENTAL_LOOKBACK_DAYS)

    start_str = start_dt.strftime("%Y-%m-%d")
    end_str = end_dt.strftime("%Y-%m-%d")
    logger.info(
        "B3 BGIc1 (Investing.com continuous contract): fetching %s → %s (full_refresh=%s)",
        start_str, end_str, full_refresh,
    )

    # 检查依赖
    try:
        import curl_cffi  # noqa: F401
    except ImportError:
        logger.warning("B3 BGIc1: curl_cffi not installed, skipping")
        return {"inserted": 0, "skipped": 0, "errors": 0}

    # 拉取数据
    success, records, err_msg = await _fetch_investing_bgi_continuous(
        _INVESTING_BGIc1_INSTRUMENT_ID,
        start_date=start_str,
        end_date=end_str,
    )

    if not success:
        logger.warning("B3 BGIc1: Investing.com fetch failed: %s", err_msg)
        return {"inserted": 0, "skipped": 0, "errors": 1}

    if not records:
        logger.warning("B3 BGIc1: Investing.com returned 0 records for %s → %s", start_str, end_str)
        return {"inserted": 0, "skipped": 0, "errors": 0}

    logger.info("B3 BGIc1: Investing.com returned %d daily bars", len(records))

    # 写入 DB
    conn = connect(source_db_path)
    conn.execute("PRAGMA foreign_keys=ON")
    total_inserted = 0
    insert_errors = 0

    try:
        for r in records:
            try:
                # Investing.com rowDateTimestamp: "2026-07-31T00:00:00Z" → "2026-07-31"
                iso_date = r["rowDateTimestamp"][:10]
                close_raw = float(r["last_closeRaw"])
                open_raw = float(r["last_openRaw"])
                high_raw = float(r["last_maxRaw"])
                low_raw = float(r["last_minRaw"])
                vol_raw = int(r.get("volumeRaw") or 0)

                # UPSERT — 兼容现有 b3_bgi_futures 表结构
                cur = conn.execute(
                    """INSERT INTO b3_bgi_futures (refdate, symbol, open, high, low, close, volume)
                       VALUES (?, ?, ?, ?, ?, ?, ?)
                       ON CONFLICT(refdate, symbol) DO UPDATE SET
                           open=excluded.open,
                           high=excluded.high,
                           low=excluded.low,
                           close=excluded.close,
                           volume=excluded.volume""",
                    (iso_date, SYMBOL, open_raw, high_raw, low_raw, close_raw, vol_raw),
                )
                if cur.rowcount > 0:
                    total_inserted += 1
            except Exception as exc:
                insert_errors += 1
                logger.debug("B3 BGIc1: insert skipped for date=%s: %s", r.get("rowDate"), exc)

        conn.commit()
    finally:
        try:
            _last = get_last_date(conn, "b3_bgi_futures", "date")
            record_fetch_meta(conn, "brazil_b3_futures", last_date=_last, row_count=total_inserted)
        except Exception as _e:
            logger.warning(
                "Swallowed exception (non-fatal, observability added): %s",
                _e, exc_info=True,
            )
        conn.close()

    # 写 fetch_state（标记完成）
    try:
        conn2 = connect(source_db_path)
        try:
            conn2.execute(
                """INSERT OR REPLACE INTO fetch_state
                   (source, dataset, slice_key, completed, row_count, updated_at, last_data_date)
                   VALUES (?, ?, ?, 1, ?, datetime('now'), ?)""",
                ("brazil_cepea", "b3_bgi_futures_continuous", "latest",
                 total_inserted, end_str),
            )
            conn2.commit()
        finally:
            conn2.close()
    except Exception:
        logger.debug("B3 BGIc1: fetch_state write failed", exc_info=True)

    logger.info(
        "B3 BGIc1: done — %d inserted/updated, %d errors",
        total_inserted, insert_errors,
    )
    return {
        "inserted": total_inserted,
        "skipped": 0,
        "errors": 0 if insert_errors == 0 else 1,
    }


# ━━━ 桌面 XLS 兜底导入（agrobr 无法覆盖的 CEPEA 指标）━━━━━━━━━━━━━━━━━━━━━━
#
# ⚠️ CEPEA 特殊性：系列数据页面受 Cloudflare 严格防护，无法程序化访问。
#    唯一可用方式：人工通过浏览器打开 URL → 自动下载 XLS → 放到桌面。
#    此映射表按 XLS sheet 标题行关键词匹配文件类型并导入。
#
# 下载 URL（浏览器打开即可自动下载 XLS）：
#   id=129: https://www.cepea.org.br/br/indicador/series/suino.aspx?id=129
#   id=182: https://www.cepea.org.br/br/indicador/series/suino.aspx?id=182
#   id=124: https://www.cepea.org.br/br/indicador/series/suino.aspx?id=124
#
# 桌面文件命名规则：CEPEA_YYYYMMDDHHMMSS.xls（CEPEA 自动生成）
# 桌面无文件 → 静默跳过（不报错）
# 桌面有文件 → 全量 INSERT OR REPLACE（幂等，可重复运行）

_DESKTOP_XLS_MAPPINGS = [
    # ── Suíno Vivo 日度 5州 (id=129) ──
    # XLS 标题行: "SUÍNO VIVO CEPEA/ESALQ (R$/kg)"
    # 列结构: Data | MG | PR | RS | SC | SP
    {
        "title_keyword": "SUÍNO VIVO",
        "exclude_keyword": "MENSAL",       # 排除月度文件
        "date_col": 0,
        "date_fmt": "%d/%m/%Y",
        "products": [
            (1, "Suíno Vivo MG CEPEA/ESALQ"),
            (2, "Suíno Vivo PR CEPEA/ESALQ"),
            (3, "Suíno Vivo RS CEPEA/ESALQ"),
            (4, "Suíno Vivo SC CEPEA/ESALQ"),
            (5, "Suíno Vivo SP CEPEA/ESALQ"),
        ],
    },
    # ── Carcaça Suína Especial (id=182) ──
    # XLS 标题行: "CARCAÇA SUÍNA ESPECIAL CEPEA/ESALQ (R$/kg)"
    # 列结构: Data | Média
    {
        "title_keyword": "CARCAÇA SUÍNA ESPECIAL",
        "date_col": 0,
        "date_fmt": "%d/%m/%Y",
        "products": [
            (1, "Carcaça Suína Especial CEPEA/ESALQ"),
        ],
    },
    # ── Suíno Vivo Mensal 5州 (id=124) ──
    # XLS 标题行: "SUÍNO VIVO CEPEA/ESALQ MENSAL (R$/kg)"
    # 列结构: Ano | Mês | MG | PR | RS | SC | SP
    {
        "title_keyword": "SUÍNO VIVO",
        "require_keyword": "MENSAL",
        "date_fmt": "ym",                   # 年+月两列
        "products": [
            (2, "Suíno Vivo Mensal MG CEPEA/ESALQ"),
            (3, "Suíno Vivo Mensal PR CEPEA/ESALQ"),
            (4, "Suíno Vivo Mensal RS CEPEA/ESALQ"),
            (5, "Suíno Vivo Mensal SC CEPEA/ESALQ"),
            (6, "Suíno Vivo Mensal SP CEPEA/ESALQ"),
        ],
    },
]

# ━━━ 运维说明：如何更新桌面 XLS 数据 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#
# 1. 在浏览器中打开上述 3 个 URL（需要先通过 Cloudflare 人机验证）
# 2. 浏览器自动下载 XLS 到下载文件夹
# 3. 将 XLS 文件移动到桌面（~/Desktop/）
# 4. 运行 fetch_brazil_cepea() — 桌面 XLS 兜底自动触发
# 5. 数据写入后可以删除桌面文件（下次运行会跳过）
#
# 注意：
# - Cloudflare cf_clearance cookie 有效期约 30 分钟，过期需重新验证
# - XLS 文件名以 CEPEA_ 开头即可，CEPEA 自动生成时间戳后缀
# - 文件内容全量导入（INSERT OR REPLACE），可放心重复运行
# - 如果桌面同时有多个 CEPEA_*.xls，全部按顺序处理


def _import_desktop_cepea_xls(conn) -> dict:
    """扫描桌面 CEPEA XLS 文件，增量导入 agrobr 无法覆盖的指标。

    规则：
    - 扫描 `~/Desktop/CEPEA_*.xls` 文件
    - 按 sheet 标题行关键词匹配 _DESKTOP_XLS_MAPPINGS
    - 增量写入 cepea_precos 表（INSERT OR REPLACE）
    - 桌面无文件则静默跳过

    Returns:
        {"inserted": int, "errors": int}
    """
    import os

    import xlrd

    desktop = os.path.expanduser("~/Desktop")
    try:
        xls_files = sorted([
            f for f in os.listdir(desktop)
            if f.startswith("CEPEA_") and f.endswith(".xls")
        ])
    except FileNotFoundError:
        logger.debug("CEPEA desktop XLS: desktop not found, skip")
        return {"inserted": 0, "errors": 0}

    if not xls_files:
        logger.debug("CEPEA desktop XLS: no CEPEA_*.xls files on desktop, skip")
        return {"inserted": 0, "errors": 0}

    total_inserted = 0
    total_errors = 0

    for fn in xls_files:
        path = os.path.join(desktop, fn)
        logger.info("CEPEA desktop XLS: processing %s", fn)

        try:
            wb = xlrd.open_workbook(path, ignore_workbook_corruption=True)
            sh = wb.sheet_by_index(0)

            if sh.nrows < 5:
                logger.warning("CEPEA desktop XLS: %s has only %d rows, skip", fn, sh.nrows)
                continue

            # 读标题行（Row 0, Col 0）确认文件类型
            title = str(sh.cell_value(0, 0)).strip().upper() if sh.ncols > 0 else ""

            # 匹配映射表
            matched = None
            for mapping in _DESKTOP_XLS_MAPPINGS:
                kw = mapping["title_keyword"]
                if kw not in title:
                    continue
                if "exclude_keyword" in mapping and mapping["exclude_keyword"] in title:
                    continue
                if "require_keyword" in mapping and mapping["require_keyword"] not in title:
                    continue
                matched = mapping
                break

            if not matched:
                logger.debug("CEPEA desktop XLS: %s — title=%r not matched, skip", fn, title[:80])
                continue

            logger.info("CEPEA desktop XLS: %s matched rule '%s'", fn, matched["title_keyword"])

            # 按映射导入
            ins, err = _import_xls_rows(conn, sh, matched, fn)
            total_inserted += ins
            total_errors += err

        except Exception as exc:
            logger.error("CEPEA desktop XLS: %s — %s", fn, exc)
            total_errors += 1

    conn.commit()
    logger.info(
        "CEPEA desktop XLS: done — %d inserted, %d errors from %d files",
        total_inserted, total_errors, len(xls_files),
    )
    return {"inserted": total_inserted, "errors": total_errors}


def _import_xls_rows(conn, sheet, mapping: dict, filename: str) -> tuple[int, int]:
    """按映射表导入单个 sheet 的行。

    Returns:
        (inserted, errors)
    """
    from datetime import datetime as dt

    inserted = 0
    errors = 0

    for r in range(4, sheet.nrows):  # 数据从 Row 4 开始
        # 解析日期
        if mapping["date_fmt"] == "ym":
            try:
                year = int(float(sheet.cell_value(r, 0)))
                month = int(float(sheet.cell_value(r, 1)))
                iso_date = f"{year}-{month:02d}-01"
            except Exception:
                continue
        else:
            raw_date = str(sheet.cell_value(r, mapping["date_col"]))
            try:
                iso_date = dt.strptime(raw_date, mapping["date_fmt"]).strftime("%Y-%m-%d")
            except Exception:
                continue

        # 逐列写入
        for col_idx, db_product in mapping["products"]:
            try:
                val = float(sheet.cell_value(r, col_idx))
            except Exception:
                continue

            try:
                conn.execute(
                    """INSERT OR REPLACE INTO cepea_precos
                       (indicador, data, brl_arroba, scraped_at)
                       VALUES (?, ?, ?, datetime('now'))""",
                    (db_product, iso_date, val),
                )
                inserted += 1
            except Exception as exc:
                logger.debug(
                    "CEPEA desktop XLS: insert failed for %s / %s: %s",
                    db_product, iso_date, exc,
                )
                errors += 1

    return inserted, errors
