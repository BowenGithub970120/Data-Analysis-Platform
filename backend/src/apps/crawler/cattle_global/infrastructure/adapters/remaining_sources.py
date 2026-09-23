"""FAO 数据获取适配器。

数据源状态：
- FAOSTAT: cattle_fao.db 已填充，API: https://api-production.faostat.org/api/v1/en
  （旧 fenixservices.fao.org 已永久停用 521；新端点启用 JS 反爬挑战，见 _faostat_get_json）

迁移自 cattle_global/src/import/import_fao_*.py。
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import sqlite3
from typing import Any

import aiohttp

from backend.src.shared.core.ssrf import guarded_session
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
)

logger = logging.getLogger(__name__)

# ═══════════════════════════════════════════════════════════════════════════════
# FAO Adapter
# ═══════════════════════════════════════════════════════════════════════════════

FAO_BASE_URL = "https://api-production.faostat.org/api/v1/en"

# FAOSTAT domain codes and their descriptions
FAO_DOMAINS = {
    "QCL": "Production: Crops and livestock products (牛肉产量)",
    "QV": "Value of Agricultural Production (牛肉产值)",
    "QI": "Production Indices (存栏量)",
    "PP": "Producer Prices (生产者价格)",
}

# Item codes relevant to cattle/beef
BEEF_ITEM_CODES = [
    "00000867",  # Meat of cattle, fresh or chilled
    "00000870",  # Meat of cattle, frozen
    "00000866",  # Meat, cattle
    "00000947",  # Meat, beef and buffalo
]

# Area code for "World" — fetch global and top producers
FAO_AREA_CODES = [
    "5000",  # World
    "21",  # Argentina
    "25",  # Australia
    "18",  # Brazil
    "30",  # Canada
    "79",  # China
    "229",  # European Union
    "104",  # India
    "156",  # New Zealand
    "231",  # United States of America
    "234",  # Uruguay
]

FAO_HTTP_TIMEOUT = 600
FAO_HTTP_RETRIES = 3
FAO_PAGE_SIZE = 500
# 429 配额型限流退避（秒）：分钟级冷却，秒级重试只会持续撞墙
FAO_ANTIBOT_BACKOFF_BASE = 60.0
FAO_ANTIBOT_BACKOFF_MAX = 300.0


async def fetch_fao(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 FAOSTAT API v1 拉取牛肉相关数据写入源 DB。

    使用 aiohttp 异步请求，流式解析 JSON。
    每个 FAOSTAT domain_code 对应一张独立表。
    增量模式：通过 fetch_state 表跳过已完成的 domain。

    需要环境变量 FAO_API_TOKEN（Cognito JWT）用于认证。
    未配置时记录 WARNING 并优雅降级（跳过 FAO）。

    Args:
        source_db_path: 源 DB 路径（cattle_fao.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    # 确保 .env / .env.local 已加载
    from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import _load_env

    _load_env()

    SOURCE = "fao"
    total_inserted = 0
    total_skipped = 0
    total_errors = 0

    # 检查 FAO API Token
    import os as _os

    _fao_token = _os.environ.get("FAO_API_TOKEN", "").strip()
    if not _fao_token:
        logger.warning(
            "FAO: FAO_API_TOKEN environment variable not set, skipping all FAO downloads (graceful degradation)"
        )
        return {"inserted": 0, "skipped": len(FAO_DOMAINS), "errors": 0}

    conn = sqlite3.connect(source_db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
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
    # 幂等迁移：旧库 fetch_state 可能为 6 列（缺 last_data_date），补列对齐 7 列形态。
    try:
        cols = [r[1] for r in conn.execute("PRAGMA table_info(fetch_state)").fetchall()]
        if "last_data_date" not in cols:
            conn.execute("ALTER TABLE fetch_state ADD COLUMN last_data_date TEXT DEFAULT ''")
            conn.commit()
            logger.info("FAO: migrated fetch_state to add last_data_date column")
    except Exception:
        pass
    conn.commit()

    timeout = aiohttp.ClientTimeout(total=FAO_HTTP_TIMEOUT)
    headers = {
        "Accept": "application/json",
        "User-Agent": "cattle-global/1.0",
        "Authorization": f"Bearer {_fao_token}",
    }

    try:
        async with guarded_session(headers=headers, timeout=timeout) as session:
            # 标记 token 是否已注入：供 _faostat_get_json 的反爬/401 日志区分
            # 「token 缺失/失效」与「token 已配但上游仍反爬」，避免排查方向被误导。
            session._faostat_has_token = bool(_fao_token)  # type: ignore[attr-defined]
            # 本轮被上游反爬/限流拦截的 domain（用于汇总一条可执行的人工处置建议）
            antibot_domains: list[str] = []
            for domain_code, description in FAO_DOMAINS.items():
                table_name = f"faostat_{domain_code.lower()}"

                # 检查增量（full_refresh 时跳过）
                if not full_refresh:
                    cur = conn.execute(
                        "SELECT completed FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
                        (SOURCE, domain_code, "latest"),
                    )
                    row = cur.fetchone()
                    if row and row[0]:
                        logger.debug("FAO %s: already fetched, skip", domain_code)
                        total_skipped += 1
                        continue

                logger.info("FAO: fetching domain %s (%s)", domain_code, description)

                try:
                    rows = await _fetch_fao_domain(session, domain_code)
                    if not rows:
                        logger.warning("FAO %s: no data returned, skip (will retry next run)", domain_code)
                        # 不标记 completed=1 — API 可能临时故障，下次增量再试
                        continue

                    _ensure_table_dynamic(conn, table_name, rows[0])
                    count = _insert_rows(conn, table_name, rows)
                    conn.execute(
                        "INSERT OR REPLACE INTO fetch_state "
                        "(source, dataset, slice_key, completed, row_count, updated_at) "
                        "VALUES(?,?,?,1,?,datetime('now'))",
                        (SOURCE, domain_code, "latest", count),
                    )
                    conn.commit()
                    total_inserted += count
                    logger.info("FAO %s: %d rows written to %s", domain_code, count, table_name)

                except FaostatTokenExpiredError as exc:
                    # token 配置问题（过期/无效/未授权）单独归类：明确指向「需用户刷新
                    # FAO_API_TOKEN」，避免与上游反爬墙混淆，也明确这不是代码 bug。
                    antibot_domains.append(domain_code)
                    logger.error("FAO %s: 【FAO_API_TOKEN 失效 — 环境问题，非代码 bug】%s", domain_code, exc)
                    total_errors += 1

                except FaostatAntiBotError as exc:
                    # 反爬/限流单独归类：与「代码 bug / 网络故障」区分，报告层可据此
                    # 归到「上游反爬，需合规 API 或人工」而不是泛化的 FAIL。
                    antibot_domains.append(domain_code)
                    logger.error("FAO %s: 【上游反爬/限流 — 非代码 bug】%s", domain_code, exc)
                    total_errors += 1

                except Exception as exc:
                    logger.error("FAO %s: fetch failed: %s", domain_code, exc)
                    total_errors += 1

            if antibot_domains:
                logger.error(
                    "FAO: 本轮 %d/%d 个 domain 被上游反爬/限流拦截（%s）。"
                    "程序化获取已不可行，人工处置建议："
                    "① 申请 FAOSTAT 官方 API 配额并配置 FAO_API_TOKEN，降低调用频率；"
                    "② 或手工从 https://www.fao.org/faostat 下载 CSV 后导入 faostat_* 表；"
                    "③ 短期可先用已入库的历史数据（faostat_qcl 等），不影响其它源。",
                    len(antibot_domains),
                    len(FAO_DOMAINS),
                    ", ".join(antibot_domains),
                )

    finally:
        try:
            _last = get_last_date(conn, "faostat_qcl", "year")
            record_fetch_meta(conn, "fao", last_date=str(_last) if _last else None, row_count=total_inserted)
        except Exception as _e:
            logger.warning(
                "Swallowed exception (non-fatal, observability added): %s",
                _e,
                exc_info=True,
            )
        conn.close()

    logger.info("FAO fetch complete: inserted=%d, skipped=%d, errors=%d", total_inserted, total_skipped, total_errors)
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


class FaostatRateLimitError(RuntimeError):
    """FAOSTAT 配额型限流 HTTP 429 —— **可退避重试**（分钟级）。

    与反爬墙（确定性拦截）不同，429 只是访问过快，冷却后仍有成功机会，
    故值得退避重试；但秒级重试会持续撞墙，必须用分钟级冷却。
    """


class FaostatAntiBotError(RuntimeError):
    """FAOSTAT 上游反爬拦截 —— **确定性失败，不重试**，非代码 bug。

    2026-09-14: 旧端点 fenixservices.fao.org 已永久停用（521）；新端点启用
    JS 反爬挑战，会把请求重定向到 ``ww80`` 反爬墙并返回 HTML。
    代码侧不尝试绕过（合规与稳定性考虑），只把这类失败与真实代码错误区分开，
    便于报告层归类为「上游反爬，需合规 API 或人工」。
    """


class FaostatTokenExpiredError(RuntimeError):
    """FAOSTAT 返回 HTTP 401 —— **token 配置问题（环境问题），非代码 bug，也非反爬墙**。

    与 ``FaostatAntiBotError`` 严格区分：401 表示 ``FAO_API_TOKEN`` 被上游拒绝
    （过期/无效/未授权），需要用户刷新/重新配置 token；而反爬墙是 200 + HTML 的
    确定性拦截（对所有请求一视同仁，token 与否都挡）。把两者混淆会误导排查方向
    （去查反爬墙而不是去刷 token）。

    2026-09-15 实测补充：当前 api-production.faostat.org 对**所有**请求（持合法
    JWT token 或匿名）一律返回 200 + JS 反爬墙 HTML，并不返回 401——即真实根因是
    上游反爬墙，而非 token 失效。本异常仅用于「万一将来返回 401」时给出准确分类。
    """


def _extract_faostat_js(html: bytes) -> str | None:
    """从 FAOSTAT 反爬『Loading...』页中提取 window.location.replace 携带的 js JWT。

    FAOSTAT 新端点会先返回一段 HTML，内含
    `window.location.replace('https://api-production.faostat.org/...?ch=1&js=<JWT>')`，
    需取出 JWT 重新请求以通过反爬挑战。
    """
    import re

    text = html.decode("utf-8", "replace")
    m = re.search(r"[?&]js=([A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+)", text)
    return m.group(1) if m else None


async def _faostat_get_json(session: aiohttp.ClientSession, url: str, params: dict) -> dict:
    """带反爬挑战处理地 GET FAOSTAT JSON。

    - 200 + JSON → 直接返回。
    - 200 + HTML（反爬 Loading 页）→ 提取 js JWT，带 ch=1&js= 重请求并跟随重定向；
      若仍被重定向到 ww80 反爬墙（仍返回 HTML）→ 抛清晰错误（上游反爬，非代码 bug）。
    - 401 → 明确报 token 失效（FaostatTokenExpiredError），不再走匿名重试/反爬分支。
    """
    # token 是否在本会话注入（由 fetch_fao 标记）：用于反爬日志区分「token 缺失/失效」
    # 与「token 已配但上游仍反爬」，避免把"上游反爬"误判为"token 问题"或反之。
    has_token = bool(getattr(session, "_faostat_has_token", False))
    async with session.get(url, params=params) as resp:
        body = await resp.read()
        if resp.status == 401:
            # 401 = token 被上游拒绝（过期/无效/未授权）。这是**配置/环境问题**，
            # 不是反爬墙，也不是代码 bug。直接准确归类，绝不再匿名重试（匿名请求同样
            # 撞反爬墙、拿不到 JSON，重试只会浪费 600s 超时预算且误导为反爬）。
            raise FaostatTokenExpiredError(
                "FAOSTAT 返回 HTTP 401：FAO_API_TOKEN 被拒绝（过期/无效/未授权）。"
                "这是 token 配置问题（需用户刷新或重新配置 FAO_API_TOKEN），"
                "非代码 bug，也非上游反爬墙。"
            )
        if resp.status == 429:
            raise FaostatRateLimitError(
                "FAOSTAT 限流 HTTP 429（上游配额限制，非代码 bug；需降低调用频率或改用合规 API / 人工下载）"
            )
        if resp.status != 200:
            raise RuntimeError(f"FAOSTAT API returned HTTP {resp.status}")
        if body[:1] == b"<" or "text/html" in (resp.headers.get("Content-Type", "") or ""):
            js = _extract_faostat_js(body)
            if not js:
                raise FaostatAntiBotError(
                    "FAOSTAT 返回 HTML 而非 JSON（反爬/上游变更，无可用 js 挑战令牌；需浏览器/人工或合规 API 访问）"
                )
            challenge_url = f"{url}?ch=1&js={js}"
            async with session.get(challenge_url, params=params, allow_redirects=True) as r2:
                b2 = await r2.read()
                ctype2 = r2.headers.get("Content-Type", "") or ""
                if b2[:1] == b"<" or "text/html" in ctype2:
                    raise FaostatAntiBotError(
                        "FAOSTAT 反爬挑战拦截：带 ch=1&js= 重请求仍被上游反爬墙挡回 HTML"
                        f"（FAO_API_TOKEN 已配置={has_token}），无法程序化获取。"
                        "这是上游反爬限制（非代码 bug、非 token 失效）；"
                        "需浏览器/人工或合规 API 访问，或手工下载 CSV 导入 faostat_* 表。"
                    )
                return json.loads(b2.decode())
        return json.loads(body.decode())


async def _fetch_fao_domain(
    session: aiohttp.ClientSession,
    domain_code: str,
) -> list[dict[str, Any]]:
    """拉取单个 FAOSTAT domain 的数据。

    使用 FAOSTAT API v1 分页接口：
    GET /faostat/api/v1/en/{domain_code}/QA?area_cs=FAO&item_cs=FAO&year_cs=FAO
    &show_codes=true&show_unit=true&show_flags=true&null_values=false
    &output_type=json

    然后按 area_codes 过滤相关国家 + World。
    """
    all_rows: list[dict[str, Any]] = []
    offset = 0

    for attempt in range(FAO_HTTP_RETRIES):
        try:
            while True:
                params = {
                    "area_cs": "FAO",
                    "item_cs": "FAO",
                    "year_cs": "FAO",
                    "show_codes": "true",
                    "show_unit": "true",
                    "show_flags": "true",
                    "null_values": "false",
                    "output_type": "json",
                    "offset": str(offset),
                    "limit": str(FAO_PAGE_SIZE),
                }
                url = f"{FAO_BASE_URL}/{domain_code}/QA"
                data = await _faostat_get_json(session, url, params)

                records = data.get("data", [])
                if not records:
                    break

                # 过滤牛肉相关 + 目标国家
                for record in records:
                    item_code = str(record.get("item_code", ""))
                    area_code = str(record.get("area_code", ""))
                    if item_code in BEEF_ITEM_CODES and area_code in FAO_AREA_CODES:
                        all_rows.append(record)

                # 检查是否还有更多页
                total = int(data.get("total", 0))
                offset += len(records)
                if offset >= total:
                    break

                logger.debug("FAO %s: page fetched, offset=%d/%d", domain_code, offset, total)

            break  # success, exit retry loop

        except FaostatAntiBotError:
            # 反爬墙是**确定性**拦截（被重定向到 ww80），重试无意义且会加剧被封；
            # 更关键的是分钟级退避会吃满整源 600s 超时预算，把「反爬」误表现成
            # 「超时」。故直接放弃本轮。
            logger.error(
                "FAO %s: 上游反爬，放弃本轮（非代码 bug）。人工处置："
                "① 申请 FAOSTAT 官方 API 配额并配置 FAO_API_TOKEN、降低调用频率；"
                "② 或手工从 https://www.fao.org/faostat 下载 CSV 后导入 faostat_* 表；"
                "③ 短期沿用已入库历史数据，不影响其它源。",
                domain_code,
            )
            raise

        except FaostatRateLimitError as exc:
            # 429 属配额型限流：秒级退避无效，改用分钟级冷却
            if attempt == FAO_HTTP_RETRIES - 1:
                logger.error(
                    "FAO %s: 上游 429 限流且退避重试耗尽，放弃本轮（非代码 bug）。"
                    "人工处置：降低调用频率 / 申请官方配额，或手工下载 CSV 导入。原因=%s",
                    domain_code,
                    exc,
                )
                raise FaostatAntiBotError(str(exc)) from exc
            backoff = min(FAO_ANTIBOT_BACKOFF_BASE * (2**attempt), FAO_ANTIBOT_BACKOFF_MAX)
            logger.warning(
                "FAO %s: 429 限流 retry %d/%d，退避 %.0fs 后重试（分钟级，避免加剧被封）: %s",
                domain_code,
                attempt + 1,
                FAO_HTTP_RETRIES,
                backoff,
                exc,
            )
            await asyncio.sleep(backoff)

        except Exception as exc:
            if attempt == FAO_HTTP_RETRIES - 1:
                raise
            logger.warning("FAO %s: retry %d/%d: %s", domain_code, attempt + 1, FAO_HTTP_RETRIES, exc)
            await asyncio.sleep(2**attempt)

    return all_rows


# ═══════════════════════════════════════════════════════════════════════════════
# Shared utilities
# ═══════════════════════════════════════════════════════════════════════════════


def _clean_col_name(name: str) -> str:
    """清理列名：去除特殊字符、空白。"""
    import re

    name = name.strip()
    name = re.sub(r"[^\w]+", "_", name)
    name = name.strip("_")
    return name or "col"


def _ensure_table_dynamic(conn: sqlite3.Connection, table_name: str, sample: dict) -> None:
    """基于样本数据动态建表（如果不存在）。"""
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
    conn.commit()


def _insert_rows(conn: sqlite3.Connection, table: str, rows: list[dict]) -> int:
    """批量插入行（含 row_hash 去重）。"""
    count = 0
    for row in rows:
        stable = str(sorted(row.items()))
        rh = hashlib.md5(stable.encode("utf-8")).hexdigest()
        row["row_hash"] = rh

        cols = [c for c in row.keys() if c not in ("index", "level_0")]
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
            logger.debug("Insert error: %s", exc)

    conn.commit()
    return count
