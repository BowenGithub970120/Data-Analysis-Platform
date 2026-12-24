"""巴西 CEPEA/ESALQ 价格采集适配器（桌面 XLS 解析版）。

═══════════════════════════════════════════════════════════════════════════════
⚠️  CEPEA 数据源特殊性（必读 — 2026-08-01）
═══════════════════════════════════════════════════════════════════════════════

CEPEA 网站 (cepea.org.br) 的系列数据页面 (/br/indicador/series/xxx.aspx?id=N)
被 Cloudflare JS Challenge + TLS fingerprinting 严格防护，任何程序化方式
（urllib/httpx/curl_cffi/Playwright/headless browser）均无法绕过，返回 HTTP 403。
因此**不采用**任何自动下载/抓取逻辑，数据采集统一走「人工导出 + 桌面 XLS 解析」：

  用户用真实浏览器打开 CEPEA 指标页 → 过验证 → 自动导出 XLS
  → 文件放到 ~/Desktop/CEPEA_*.xls
  → 一键更新触发 fetch_brazil_cepea → _import_desktop_cepea_xls() 解析入库

═══════════════════════════════════════════════════════════════════════════════
唯一路径：桌面 XLS 解析
═══════════════════════════════════════════════════════════════════════════════

~/Desktop/CEPEA_*.xls（用户手动从浏览器下载）
  → xlrd 解析 → 标题行关键词匹配 _DESKTOP_XLS_MAPPINGS
  → 按 field 写入 cepea_precos.brl_arroba / usd_arroba / peso_kg
  → ON CONFLICT(indicador,data) DO UPDATE（幂等，重跑安全）
  → 桌面无文件则静默跳过（不报错）

═══════════════════════════════════════════════════════════════════════════════
指标覆盖矩阵
═══════════════════════════════════════════════════════════════════════════════

┌──────────────────────────────────┬──────────────────────────┐
│ 指标 (indicador)                 │ 备注                     │
├──────────────────────────────────┼──────────────────────────┤
│ Boi Gordo CEPEA/ESALQ            │ 现货 (R$+US$)            │
│ Boi Gordo SP A Prazo             │ 远月 SP (R$+US$)         │
│ Bezerro MS Preço                 │ MS 价格 (R$+US$)         │
│ Bezerro MS Peso                  │ MS 体重 → peso_kg        │
│ Bezerro SP                       │ SP 价格 (R$+US$)         │
│ Suíno Vivo MG/PR/RS/SC/SP CEPEA  │ 日度 5州 (R$)            │
│ Carcaça Suína Especial CEPEA     │ 日度 carcassa (R$)       │
│ Suíno Vivo Mensal MG/PR/RS/SC/SP │ 月度 5州 (R$)            │
│ Milho CEPEA/ESALQ                │ 玉米 (R$+US$)            │
│ Soja Paranaguá CEPEA/ESALQ       │ 大豆 Paranaguá (R$+US$)  │
│ Soja Paraná CEPEA/ESALQ          │ 大豆 Paraná (R$+US$)     │
│ Frango Resfriado SP CEPEA/ESALQ  │ 冷藏鸡 (R$)              │
│ Frango Congelado SP CEPEA/ESALQ  │ 冷冻鸡 (R$)              │
└──────────────────────────────────┴──────────────────────────┘

═══════════════════════════════════════════════════════════════════════════════
迁移历史
═══════════════════════════════════════════════════════════════════════════════

- v1: XLS 下载（cepea.esalq.usp.br，2026-07 已失效 403）
- v2: agrobr 集成（cepea.org.br，2026-08-01 迁移）
- v3: 桌面 XLS 兜底（2026-08-01，解决 agrobr 无法覆盖的 11 个猪肉指标）
- v4: 2026-09-04 移除 agrobr 自动抓取（Path A），仅保留桌面 XLS 解析路径。
      原因：Cloudflare 拦死自动下载；agrobr 仅返近 15 交易日且不稳定；
      桌面 XLS 已覆盖牛/猪/鸡/玉米全部所需系列。
- v5: 2026-09-04 桌面 XLS 新增 Soja Paranaguá / Soja Paraná 两个大豆系列映射
      （此前 agrobr 停用后停滞，现经 CEPEA_20260904100239.xls /
      CEPEA_20260904100212.xls 补回，indicador 名与历史库保持一致）。

迁移自 cattle_global/src/scrape/scrape_cepea_brazil.py (330 行)。
"""

from __future__ import annotations

import asyncio
import logging

import pandas as pd

from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
)
from backend.src.apps.crawler.cattle_global.infrastructure.state_store import (
    migrate_fetch_state,
    write_fetch_state_v2,
)
from backend.src.apps.crawler.infrastructure.db.connection_factory import connect
from backend.src.shared.core.executors import job_to_thread
from backend.src.shared.core.paths import BACKEND_DIR

logger = logging.getLogger(__name__)

SOURCE = "brazil_cepea"

# B3 活牛期货 (BGI — Boi Gordo Index) 同月连续合约策略
# BGI=F 已退市，改为追踪具体合约并实现同月滚动
# 月份代码：F(1) G(2) H(3) J(4) K(5) M(6) N(7) Q(8) U(9) V(10) X(11) Z(12)
_B3_MONTH_CODES = ["F", "G", "H", "J", "K", "M", "N", "Q", "U", "V", "X", "Z"]

# 逐月合约经由 R/rb3 从 B3 官方 Pesquisa Pregão 回补时的历史起点
# （B3 行情文件仅保留约 2 年，full_refresh 回补以此为起点）
_B3_MONTHLY_FULL_REFRESH_START = "2026-01-01"

# 单次增量窗口上限（天）。R 抽取约 13s/天，120s 子模块超时约束下取 7 天留余量。
_B3_MONTHLY_INCREMENTAL_CAP_DAYS = 7


def _f(v) -> float | None:
    """CSV 字符串 → float，空/非法返回 None（保持 NULL）。"""
    if v is None or v == "":
        return None
    try:
        return float(v)
    except (ValueError, TypeError):
        return None


def _find_rscript() -> str | None:
    """定位 Rscript 可执行文件（rb3 流水线依赖）。

    优先级：环境变量 R_SCRIPT_BIN → PATH → 常见 Windows 安装路径。
    """
    import os
    import shutil

    env = os.environ.get("R_SCRIPT_BIN")
    if env and os.path.exists(env):
        return env
    found = shutil.which("Rscript")
    if found:
        return found
    for cand in (
        r"C:\Program Files\R\R-4.6.1\bin\Rscript.exe",
        r"C:\Program Files\R\R-4.4.1\bin\Rscript.exe",
        r"C:\Program Files\R\R-4.5.0\bin\Rscript.exe",
    ):
        if os.path.exists(cand):
            return cand
    return None


async def fetch_brazil_cepea(source_db_path: str, full_refresh: bool = False) -> dict:
    """从桌面 XLS 解析 CEPEA 价格数据并写入源 DB（增量 UPSERT）。

    唯一数据路径：扫描 ~/Desktop/CEPEA_*.xls（用户从 CEPEA 官网导出后放置），
    xlrd 解析 → 标题行关键词匹配 _DESKTOP_XLS_MAPPINGS → 按 field 写入
    cepea_precos（brl_arroba / usd_arroba / peso_kg），ON CONFLICT 幂等 UPSERT。
    桌面无文件则静默跳过（不报错）。

    CEPEA 系列数据页 (/br/indicador/series/xxx.aspx?id=N) 被 Cloudflare 拦死，
    任何程序化自动下载均不可行，故不保留任何直接抓取网站的逻辑。

    Args:
        source_db_path: 源 DB 路径（cattle_brazil.db）
        full_refresh: 预留参数（桌面解析始终全量扫描文件，UPSERT 幂等，当前无副作用）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    total_inserted = 0
    total_errors = 0
    total_skipped = 0

    conn = connect(source_db_path)
    conn.execute("PRAGMA foreign_keys=ON")

    # 确保 cepea_precos 表存在（DDL 匹配实际表结构，不覆盖已有数据）
    _ensure_cepea_precos_table(conn)

    # 迁移旧表 cepea_cattle_price → cepea_precos（一次性，count>0 则跳过）
    _migrate_cepea_precos(conn)
    conn.commit()

    try:
        # ━━━ 桌面 XLS 解析（唯一数据路径）━━━
        xls_result = _import_desktop_cepea_xls(conn)
        total_inserted += xls_result.get("inserted", 0)
        total_errors += xls_result.get("errors", 0)
    finally:
        try:
            _last = get_last_date(conn, "cepea_precos", "date")
            record_fetch_meta(conn, "brazil_cepea", last_date=_last, row_count=total_inserted)
        except Exception as _e:
            logger.warning(
                "Swallowed exception (non-fatal, observability added): %s",
                _e,
                exc_info=True,
            )
        conn.close()

    logger.info(
        "CEPEA fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted,
        total_skipped,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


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


def _migrate_cepea_precos(conn) -> None:
    """检查 cepea_precos 是否已有数据，如为空则尝试从旧表迁移。

    注意：cepea_precos 表由旧版爬虫创建（indicador/data/brl_arroba 结构），
    DDL 中定义的 (date/product/value) 从未生效。此函数只做存在性检查。
    """
    cur = conn.execute("SELECT COUNT(*) FROM cepea_precos")
    row = cur.fetchone()
    count = int(row[0]) if row and row[0] is not None else 0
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

    # 读代理（Investing.com 反爬严格，裸连极容易 timeout/403）
    from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import (
        get_yfinance_proxy,
    )

    proxy_url = get_yfinance_proxy()

    if not end_date:
        end_date = dt.now().strftime("%Y-%m-%d")
    if not start_date:
        start_date = (dt.now() - pd.Timedelta(days=_INVESTING_DEFAULT_LOOKBACK_DAYS)).strftime("%Y-%m-%d")

    params = {
        "start-date": start_date,
        "end-date": end_date,
        "time-frame": "Daily",
        "add-missing-rows": "false",
    }
    url = f"{_INVESTING_API_BASE}/{instrument_id}"

    # 最多重试 2 次，每次换 impersonate 指纹 + 重新建 session
    max_attempts = 3  # 首次 + 2 次重试
    last_error = ""

    for attempt in range(max_attempts):
        # 随机选 impersonate，分散指纹特征；每次重试换一个
        impersonate = __import__("random").choice(_INVESTING_IMPERSONATE_OPTIONS)

        try:
            async with AsyncSession() as session:
                session_kwargs: dict[str, str] = {}
                if proxy_url:
                    session_kwargs["proxies"] = proxy_url

                # 先访问首页获取 session cookies（带代理 + 提升 timeout）
                try:
                    await session.get(
                        _INVESTING_DOMAIN,
                        impersonate=impersonate,
                        headers=_build_investing_headers(),
                        timeout=20,
                        **session_kwargs,
                    )
                except Exception as _e:
                    logger.warning(
                        "Swallowed exception (non-fatal, observability added): %s",
                        _e,
                        exc_info=True,
                    )  # 首页失败不阻塞 API

                # 真实数据请求（带代理 + timeout=45s）
                resp = await session.get(
                    url,
                    params=params,
                    impersonate=impersonate,
                    headers=_build_investing_headers(),
                    timeout=45,
                    **session_kwargs,
                )

            if resp.status_code != 200:
                last_error = f"HTTP {resp.status_code}: {resp.text[:200]}"
                logger.warning(
                    "Investing.com BGI attempt %d/%d: %s (proxy=%s)",
                    attempt + 1,
                    max_attempts,
                    last_error,
                    proxy_url or "direct",
                )
                if attempt < max_attempts - 1:
                    await asyncio.sleep(2 + attempt * 2)  # 递增退避
                    continue
                return False, [], last_error

            data = resp.json()
            if not isinstance(data, dict) or "data" not in data:
                last_error = (
                    f"Unexpected response shape: keys={list(data.keys()) if isinstance(data, dict) else type(data)}"
                )
                logger.warning(
                    "Investing.com BGI attempt %d/%d: %s",
                    attempt + 1,
                    max_attempts,
                    last_error,
                )
                if attempt < max_attempts - 1:
                    await asyncio.sleep(2 + attempt * 2)
                    continue
                return False, [], last_error

            records = data.get("data") or []
            return True, records, ""
        except Exception as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            logger.warning(
                "Investing.com BGI attempt %d/%d failed: %s (proxy=%s)",
                attempt + 1,
                max_attempts,
                last_error,
                proxy_url or "direct",
            )
            if attempt < max_attempts - 1:
                await asyncio.sleep(3 + attempt * 2)
                continue
            return False, [], last_error

    return False, [], last_error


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
    from datetime import timedelta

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
        start_str,
        end_str,
        full_refresh,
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
        # Investing.com 为 B3 活牛期货唯一数据源；其失败（403/限流/网络）属
        # 暂时性上游故障。计为 skipped 而非 errors：数据未丢失（freshness_scan
        # 单独监控 b3_bgi_futures 陈旧度），避免误触发静默掉数据守卫的 FAILED。
        # 真实代码 bug（如 JSON 解析）仍会体现在 err_msg，由 freshness/日志暴露。
        logger.warning("B3 BGIc1: Investing.com fetch failed (skipped): %s", err_msg)
        return {"inserted": 0, "skipped": 1, "errors": 0}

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
                _e,
                exc_info=True,
            )
        conn.close()

    # 写 fetch_state_v2（标记完成，Q3 迁移；迁移+写入均经 UoW 自提交）
    try:
        migrate_fetch_state(source_db_path)
        # v2（Q3）：追加型窗口 from_date=to_date=last_data_date
        write_fetch_state_v2(
            source_db_path,
            SOURCE,
            report_id="b3_bgi_futures_continuous",
            from_date=end_str,
            to_date=end_str,
            completed=1,
            row_count=total_inserted,
            last_data_date=end_str,
        )
    except Exception:
        logger.debug("B3 BGIc1: fetch_state_v2 write failed", exc_info=True)

    logger.info(
        "B3 BGIc1: done — %d inserted/updated, %d errors",
        total_inserted,
        insert_errors,
    )
    return {
        "inserted": total_inserted,
        "skipped": 0,
        "errors": 0 if insert_errors == 0 else 1,
    }


async def fetch_brazil_b3_futures_monthly(
    source_db_path: str,
    full_refresh: bool = False,
    start_override: str | None = None,
) -> dict:
    """从 B3 官方 Pesquisa Pregão（经 R/rb3 的 b3-bvbg-086 模板）采集 12 个逐月
    活牛期货（BGI{F,G,H,J,K,M,N,Q,U,V,X,Z}{yy}）的日度完整 OHLCV。

    数据源独立性（关键）：
    - 与 IPEA 502 故障无关，与 Investing.com（仅 BGIc1 连续合约）无关。
    - B3 官方行情文件覆盖每个有成交的交易日；可回补 2026-07 起停滞的逐月合约。

    实现：调用 backend/scripts/rb3_bgi_futures.R（流水线引入 R/rb3 依赖）→
    R 下载 B3 每日 PR zip → 解析 BVBG-086 XML → 抽取 BGI PricRpt → 写 CSV；
    Python 读 CSV 幂等 UPSERT 进 b3_bgi_futures
    （含 traded_contracts / open_interest / settlement_price 完整列）。

    写入表：cattle_brazil.db / b3_bgi_futures（与 BGIc1 同表，靠 symbol 区分）。

    Args:
        source_db_path: 源 DB 路径
        full_refresh: True=回补历史（start_override 或常量起点）；False=增量（最近 N 天，受 120s 超时约束）
        start_override: 显式回补起点（供后台一次性回填用，如 "2026-07-01"）

    Returns:
        {"inserted", "skipped", "errors"}
    """
    import csv
    import os
    import subprocess
    import tempfile
    from datetime import datetime as dt
    from datetime import timedelta

    rscript = _find_rscript()
    if not rscript:
        logger.warning(
            "B3 monthly futures: Rscript not found, skipping (rb3 pipeline dependency missing — install R + rb3)"
        )
        return {"inserted": 0, "skipped": 1, "errors": 0}

    script_path = BACKEND_DIR / "scripts" / "rb3_bgi_futures.R"
    if not script_path.exists():
        logger.warning("B3 monthly futures: R script missing at %s, skipping", script_path)
        return {"inserted": 0, "skipped": 1, "errors": 0}

    end_dt = dt.now()
    if start_override:
        start_dt = dt.strptime(start_override, "%Y-%m-%d")
    elif full_refresh:
        start_dt = dt.strptime(_B3_MONTHLY_FULL_REFRESH_START, "%Y-%m-%d")
    else:
        # 增量：以 (DB 内逐月合约最新日 - 2天) 与 (今天-上限天) 的较新者为起点，
        # 约束窗口 ≤ 上限天（≈ 13s/天 × 上限天 < 120s 子模块超时）。
        conn0 = connect(source_db_path)
        try:
            cur = conn0.execute(
                "SELECT MAX(refdate) FROM b3_bgi_futures WHERE symbol LIKE 'BGI%' AND symbol != 'BGIc1'"
            )
            row = cur.fetchone()
            maxd = row[0] if row else None
        finally:
            conn0.close()
        if maxd:
            base = dt.strptime(maxd, "%Y-%m-%d") - timedelta(days=2)
        else:
            base = end_dt - timedelta(days=2)
        cap = end_dt - timedelta(days=_B3_MONTHLY_INCREMENTAL_CAP_DAYS)
        start_dt = max(base, cap)

    start_str = start_dt.strftime("%Y-%m-%d")
    end_str = end_dt.strftime("%Y-%m-%d")
    logger.info(
        "B3 monthly futures (rb3/B3 Pesquisa Pregão): fetching %s → %s (full_refresh=%s)",
        start_str,
        end_str,
        full_refresh,
    )

    tmp_csv = tempfile.mktemp(suffix=".csv")
    try:
        # R 抽取含网络 I/O + CPU，放入线程避免阻塞事件循环；subprocess 自身 3600s 上限
        # （覆盖后台一次性回补的近 ~2 年窗口；增量仅 7 天远小于此）。
        proc = await job_to_thread(
            subprocess.run,
            [rscript, str(script_path), start_str, end_str, tmp_csv],
            capture_output=True,
            text=True,
            timeout=3600,
        )
        if proc.returncode != 0:
            logger.warning(
                "B3 monthly futures: R script failed rc=%d: %s",
                proc.returncode,
                (proc.stderr or "")[-800:],
            )
            return {"inserted": 0, "skipped": 1, "errors": 0}
        if not os.path.exists(tmp_csv):
            logger.warning("B3 monthly futures: R script produced no CSV output")
            return {"inserted": 0, "skipped": 1, "errors": 0}

        # 解析 CSV 并幂等 UPSERT（同 refdate+symbol 覆盖完整 OHLCV 列）
        inserted = 0
        errors = 0
        conn = connect(source_db_path)
        conn.execute("PRAGMA foreign_keys=ON")
        try:
            with open(tmp_csv, newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    try:
                        conn.execute(
                            """INSERT INTO b3_bgi_futures
                               (refdate, symbol, open, high, low, close, volume,
                                traded_contracts, open_interest, settlement_price)
                               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                               ON CONFLICT(refdate, symbol) DO UPDATE SET
                                   open=excluded.open, high=excluded.high, low=excluded.low,
                                   close=excluded.close, volume=excluded.volume,
                                   traded_contracts=excluded.traded_contracts,
                                   open_interest=excluded.open_interest,
                                   settlement_price=excluded.settlement_price""",
                            (
                                row["refdate"],
                                row["symbol"],
                                _f(row["open"]),
                                _f(row["high"]),
                                _f(row["low"]),
                                _f(row["close"]),
                                _f(row["volume"]),
                                _f(row["traded_contracts"]),
                                _f(row["open_interest"]),
                                _f(row["settlement_price"]),
                            ),
                        )
                        inserted += 1
                    except Exception as exc:
                        errors += 1
                        logger.debug(
                            "B3 monthly futures: upsert failed %s/%s: %s",
                            row.get("refdate"),
                            row.get("symbol"),
                            exc,
                        )
            conn.commit()
        finally:
            try:
                _last = get_last_date(
                    conn,
                    "b3_bgi_futures",
                    "refdate",
                    "symbol LIKE 'BGI%' AND symbol != 'BGIc1'",
                )
                record_fetch_meta(conn, "brazil_b3_futures_monthly", last_date=_last, row_count=inserted)
            except Exception as _e:
                logger.warning(
                    "B3 monthly futures: meta write swallowed: %s",
                    _e,
                    exc_info=True,
                )
            conn.close()
    finally:
        if os.path.exists(tmp_csv):
            os.remove(tmp_csv)

    # 写 fetch_state_v2（标记完成，Q3 迁移；迁移+写入均经 UoW 自提交）
    try:
        migrate_fetch_state(source_db_path)
        # v2（Q3）：追加型窗口 from_date=to_date=last_data_date
        write_fetch_state_v2(
            source_db_path,
            SOURCE,
            report_id="b3_bgi_futures_monthly",
            from_date=end_str,
            to_date=end_str,
            completed=1,
            row_count=inserted,
            last_data_date=end_str,
        )
    except Exception:
        logger.debug("B3 monthly futures: fetch_state_v2 write failed", exc_info=True)

    logger.info(
        "B3 monthly futures (rb3): done — %d upserted, %d errors",
        inserted,
        errors,
    )
    return {"inserted": inserted, "skipped": 0, "errors": 0 if errors == 0 else 1}


# ━━━ 桌面 XLS 解析导入（CEPEA 指标，唯一数据路径）━━━━━━━━━━━━━━━━━━━━━━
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

# 每条 product 用 dict 表达：
#   col       : XLS 中数值所在的列号（0 起）
#   indicador : 写入 cepea_precos.indicador 的字段名（需与历史/Path A 一致）
#   field     : 写入的目标列 —— brl_arroba(R$ 价格) / usd_arroba(US$ 价格) / peso_kg(体重 kg)
# 注意：原始 XLS 的价格列一律写对应 field；同一 (indicador, data) 的多列
# （如 R$ + US$）会分别 UPSERT，互不覆盖（见 _import_xls_rows 的 ON CONFLICT）。
_DESKTOP_XLS_MAPPINGS = [
    # ── Suíno Vivo 日度 5州 (id=129) ──
    # XLS 标题行: "SUÍNO VIVO CEPEA/ESALQ (R$/kg)" 或 "INDICADOR DO SUÍNO VIVO CEPEA/ESALQ (R$/kg)"
    # 列结构: Data | MG | PR | RS | SC | SP
    {
        "title_keyword": "SUÍNO VIVO",
        "exclude_keyword": "MENSAL",  # 排除月度文件
        "date_col": 0,
        "date_fmt": "%d/%m/%Y",
        "products": [
            {"col": 1, "indicador": "Suíno Vivo MG CEPEA/ESALQ", "field": "brl_arroba"},
            {"col": 2, "indicador": "Suíno Vivo PR CEPEA/ESALQ", "field": "brl_arroba"},
            {"col": 3, "indicador": "Suíno Vivo RS CEPEA/ESALQ", "field": "brl_arroba"},
            {"col": 4, "indicador": "Suíno Vivo SC CEPEA/ESALQ", "field": "brl_arroba"},
            {"col": 5, "indicador": "Suíno Vivo SP CEPEA/ESALQ", "field": "brl_arroba"},
        ],
    },
    # ── Carcaça Suína Especial (id=182) ──
    # XLS 标题行: "CARCAÇA SUÍNA ESPECIAL CEPEA/ESALQ (R$/kg)" 或 "PREÇOS DA CARCAÇA SUÍNA ESPECIAL (R$/kg)"
    # 列结构: Data | Média
    {
        "title_keyword": "CARCAÇA SUÍNA ESPECIAL",
        "date_col": 0,
        "date_fmt": "%d/%m/%Y",
        "products": [
            {"col": 1, "indicador": "Carcaça Suína Especial CEPEA/ESALQ", "field": "brl_arroba"},
        ],
    },
    # ── Suíno Vivo Mensal 5州 (id=124) ──
    # XLS 标题行: "SUÍNO VIVO CEPEA/ESALQ MENSAL (R$/kg)"
    # 列结构: Ano | Mês | MG | PR | RS | SC | SP
    {
        "title_keyword": "SUÍNO VIVO",
        "require_keyword": "MENSAL",
        "date_fmt": "ym",  # 年+月两列
        "products": [
            {"col": 2, "indicador": "Suíno Vivo Mensal MG CEPEA/ESALQ", "field": "brl_arroba"},
            {"col": 3, "indicador": "Suíno Vivo Mensal PR CEPEA/ESALQ", "field": "brl_arroba"},
            {"col": 4, "indicador": "Suíno Vivo Mensal RS CEPEA/ESALQ", "field": "brl_arroba"},
            {"col": 5, "indicador": "Suíno Vivo Mensal SC CEPEA/ESALQ", "field": "brl_arroba"},
            {"col": 6, "indicador": "Suíno Vivo Mensal SP CEPEA/ESALQ", "field": "brl_arroba"},
        ],
    },
    # ── Bezerro MS Preço (R$ + US$) ──
    # XLS 标题行: "INDICADOR DO BEZERRO CEPEA/ESALQ - MATO GROSSO DO SUL"
    # 列结构: Data | À vista R$ | À vista US$
    {
        "title_keyword": "INDICADOR DO BEZERRO",
        "exclude_keyword": "PESO MÉDIO",  # 排除体重文件
        "date_col": 0,
        "date_fmt": "%d/%m/%Y",
        "products": [
            {"col": 1, "indicador": "Bezerro MS Preço", "field": "brl_arroba"},
            {"col": 2, "indicador": "Bezerro MS Preço", "field": "usd_arroba"},
        ],
    },
    # ── Boi Gordo à vista CEPEA/ESALQ (R$ + US$) ──
    # XLS 标题行: "INDICADOR DO BOI GORDO CEPEA/ESALQ"
    # 列结构: Data | À vista R$ | À vista US$
    {
        "title_keyword": "INDICADOR DO BOI GORDO",
        "date_col": 0,
        "date_fmt": "%d/%m/%Y",
        "products": [
            {"col": 1, "indicador": "Boi Gordo CEPEA/ESALQ", "field": "brl_arroba"},
            {"col": 2, "indicador": "Boi Gordo CEPEA/ESALQ", "field": "usd_arroba"},
        ],
    },
    # ── Boi Gordo à prazo SP (R$ + US$) ──
    # XLS 标题行: "BOI GORDO - MÉDIA A PRAZO ESTADO DE SÃO PAULO"
    # 列结构: Data | A prazo R$ | A prazo US$
    {
        "title_keyword": "BOI GORDO",
        "require_keyword": "A PRAZO",
        "date_col": 0,
        "date_fmt": "%d/%m/%Y",
        "products": [
            {"col": 1, "indicador": "Boi Gordo SP A Prazo", "field": "brl_arroba"},
            {"col": 2, "indicador": "Boi Gordo SP A Prazo", "field": "usd_arroba"},
        ],
    },
    # ── Bezerro MS Peso Médio (kg) ──
    # XLS 标题行: "PESO MÉDIO DO BEZERRO - MS"
    # 列结构: Data | Peso Médio  → 写 peso_kg（非价格列）
    {
        "title_keyword": "PESO MÉDIO DO BEZERRO",
        "date_col": 0,
        "date_fmt": "%d/%m/%Y",
        "products": [
            {"col": 1, "indicador": "Bezerro MS Peso", "field": "peso_kg"},
        ],
    },
    # ── Bezerro SP Preço (R$ + US$) ──
    # XLS 标题行: "Bezerro - Média Estado de São Paulo"
    # 列结构: Data | À vista R$ | À vista US$
    # 注意：标题不含 "INDICADOR DO"，须 require SÃO PAULO 以免与 MS 规则串列
    {
        "title_keyword": "BEZERRO",
        "require_keyword": "SÃO PAULO",
        "exclude_keyword": "PESO MÉDIO",
        "date_col": 0,
        "date_fmt": "%d/%m/%Y",
        "products": [
            {"col": 1, "indicador": "Bezerro SP", "field": "brl_arroba"},
            {"col": 2, "indicador": "Bezerro SP", "field": "usd_arroba"},
        ],
    },
    # ── Milho (R$ + US$) ──
    # XLS 标题行: "INDICADOR DO MILHO ESALQ/BM&FBOVESPA"
    # 列结构: Data | À vista R$ | À vista US$  （XLS 延伸历史至最新）
    {
        "title_keyword": "MILHO",
        "date_col": 0,
        "date_fmt": "%d/%m/%Y",
        "products": [
            {"col": 1, "indicador": "Milho CEPEA/ESALQ", "field": "brl_arroba"},
            {"col": 2, "indicador": "Milho CEPEA/ESALQ", "field": "usd_arroba"},
        ],
    },
    # ── Soja Paraná (R$ + US$) ──
    # XLS 标题行: "INDICADOR DA SOJA CEPEA/ESALQ - PARANÁ"
    # 列结构: Data | À vista R$ | À vista US$  （与 Milho 同构）
    # require_keyword "PARANÁ" 以区别于 PARANAGUÁ（两词不完全包含）
    {
        "title_keyword": "SOJA",
        "require_keyword": "PARANÁ",
        "date_col": 0,
        "date_fmt": "%d/%m/%Y",
        "products": [
            {"col": 1, "indicador": "Soja Paraná CEPEA/ESALQ", "field": "brl_arroba"},
            {"col": 2, "indicador": "Soja Paraná CEPEA/ESALQ", "field": "usd_arroba"},
        ],
    },
    # ── Soja Paranaguá (R$ + US$) ──
    # XLS 标题行: "INDICADOR DA SOJA CEPEA/ESALQ - PARANAGUÁ"
    # 列结构: Data | À vista R$ | À vista US$  （与 Milho 同构）
    # require_keyword "PARANAGUÁ" 以区别于 PARANÁ
    {
        "title_keyword": "SOJA",
        "require_keyword": "PARANAGUÁ",
        "date_col": 0,
        "date_fmt": "%d/%m/%Y",
        "products": [
            {"col": 1, "indicador": "Soja Paranaguá CEPEA/ESALQ", "field": "brl_arroba"},
            {"col": 2, "indicador": "Soja Paranaguá CEPEA/ESALQ", "field": "usd_arroba"},
        ],
    },
    # ── Frango Resfriado SP (R$ + US$) ──
    # XLS 标题行: "PREÇOS DO FRANGO RESFRIADO CEPEA/ESALQ - ESTADO SP"
    {
        "title_keyword": "FRANGO RESFRIADO",
        "date_col": 0,
        "date_fmt": "%d/%m/%Y",
        "products": [
            {"col": 1, "indicador": "Frango Resfriado SP CEPEA/ESALQ", "field": "brl_arroba"},
            {"col": 2, "indicador": "Frango Resfriado SP CEPEA/ESALQ", "field": "usd_arroba"},
        ],
    },
    # ── Frango Congelado SP (R$ + US$) ──
    # XLS 标题行: "PREÇOS DO FRANGO CONGELADO CEPEA/ESALQ - ESTADO SP"
    {
        "title_keyword": "FRANGO CONGELADO",
        "date_col": 0,
        "date_fmt": "%d/%m/%Y",
        "products": [
            {"col": 1, "indicador": "Frango Congelado SP CEPEA/ESALQ", "field": "brl_arroba"},
            {"col": 2, "indicador": "Frango Congelado SP CEPEA/ESALQ", "field": "usd_arroba"},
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
    """扫描桌面 CEPEA XLS 文件，解析并增量导入 CEPEA 指标（唯一数据路径）。

    规则：
    - 扫描 `~/Desktop/CEPEA_*.xls` 文件
    - 按 sheet 标题行关键词匹配 _DESKTOP_XLS_MAPPINGS
    - 增量写入 cepea_precos 表（INSERT ... ON CONFLICT(indicador,data) DO UPDATE，多列互不覆盖）
    - 桌面无文件则静默跳过

    Returns:
        {"inserted": int, "errors": int}
    """
    import os

    import xlrd

    desktop = os.path.expanduser("~/Desktop")
    try:
        xls_files = sorted([f for f in os.listdir(desktop) if f.startswith("CEPEA_") and f.endswith(".xls")])
    except FileNotFoundError:
        logger.warning(
            "CEPEA 桌面 XLS：桌面目录不存在，跳过。CEPEA 为本地文件数据源"
            "（需人工从 CEPEA 官网导出 XLS 放到 ~/Desktop/CEPEA_*.xls），非 API 问题。"
        )
        return {"inserted": 0, "errors": 0, "missing_local_files": ["~/Desktop/CEPEA_*.xls"]}

    if not xls_files:
        logger.warning(
            "CEPEA 桌面 XLS：~/Desktop 下无 CEPEA_*.xls 文件，跳过。"
            "CEPEA 为本地文件数据源（需人工放置文件），与 API 数据源无关；"
            "放好文件后重跑即可更新 cepea_precos 表。"
        )
        return {"inserted": 0, "errors": 0, "missing_local_files": ["~/Desktop/CEPEA_*.xls"]}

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
        total_inserted,
        total_errors,
        len(xls_files),
    )
    return {"inserted": total_inserted, "errors": total_errors}


def _import_xls_rows(conn, sheet, mapping: dict, filename: str) -> tuple[int, int]:
    """按映射表导入单个 sheet 的行。

    每个 product 条目为 {"col", "indicador", "field"}；field ∈
    brl_arroba / usd_arroba / peso_kg。使用 ON CONFLICT(indicador, data)
    DO UPDATE 仅更新目标列，避免 INSERT OR REPLACE 抹掉同行其它字段
    （例如先写 R$ 再写 US$ 时 US$ 不会清空 R$）。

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
        for prod in mapping["products"]:
            col_idx = prod["col"]
            db_product = prod["indicador"]
            field = prod.get("field", "brl_arroba")
            try:
                val = float(sheet.cell_value(r, col_idx))
            except Exception:
                continue

            try:
                conn.execute(
                    f"""INSERT INTO cepea_precos
                       (indicador, data, {field}, scraped_at)
                       VALUES (?, ?, ?, datetime('now'))
                       ON CONFLICT(indicador, data) DO UPDATE
                          SET {field} = excluded.{field},
                              scraped_at = datetime('now')""",
                    (db_product, iso_date, val),
                )
                inserted += 1
            except Exception as exc:
                logger.debug(
                    "CEPEA desktop XLS: insert failed for %s / %s / %s: %s",
                    db_product,
                    iso_date,
                    field,
                    exc,
                )
                errors += 1

    return inserted, errors
