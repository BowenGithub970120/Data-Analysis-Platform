"""美国 USDA NASS/ERS 数据下载适配器。

数据来源：USDA (United States Department of Agriculture)。
下载方式：静态文件下载（ZIP/XLSX/CSV）→ 解析 → 写入源 DB。

子模块：
- USDA ERS: 6 个文件（livestock-domestic-data, meat-statistics, meat-supply 等）
- USDA NASS: 4 个 ZIP 报告（牲畜屠宰月报 + 肉牛存栏半年报）

环境变量：
- USDA_NASS_API_KEY: USDA NASS Quick Stats API 密钥（可选，无则跳过 NASS）

迁移自 cattle_global/src/usa/download_nass.py + download_ers.py。
"""

from __future__ import annotations

import io
import logging
import sqlite3
import zipfile
from pathlib import Path

import aiohttp

from backend.src.shared.core.ssrf import guarded_session
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
    should_skip_api_call,
)

logger = logging.getLogger(__name__)

SOURCE = "usa"

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# USDA ERS 文件
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

ERS_FILES = [
    {
        "key": "livestock_domestic",
        "url": "https://www.ers.usda.gov/media/5536/livestock-prices.xlsx?v=83597",
        "desc": "牲畜国内数据（牲畜价格）",
    },
    {
        "key": "meat_statistics",
        "url": "https://www.ers.usda.gov/media/5528/meat-statistics-tables-recent.xlsx?v=45786",
        "desc": "肉类统计近期表",
    },
    {
        "key": "meat_supply",
        "url": "https://www.ers.usda.gov/media/5530/meat-supply-and-disappearance-tables-recent.xlsx?v=61003",
        "desc": "肉类供需近期表",
    },
    {
        "key": "livestock_prices",
        "url": "https://www.ers.usda.gov/media/5538/wholesale-prices.xlsx?v=10002",
        "desc": "批发价格",
    },
    {
        "key": "heifers_herd",
        "url": "https://www.ers.usda.gov/media/5529/meat-statistics-tables-historical.xlsx?v=12612",
        "desc": "肉类统计历史表",
    },
    {
        "key": "feeder_supply",
        "url": "https://www.ers.usda.gov/media/5531/meat-supply-and-disappearance-tables-historical.xlsx?v=31214",
        "desc": "肉类供需历史表",
    },
]

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# USDA NASS 报告（Cornell 仓库）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

NASS_BASE = "https://usda.library.cornell.edu"

NASS_FILES = [
    (f"{NASS_BASE}/sites/default/release-files/795949/lstk0626.zip", "lstk_202606.zip", "牲畜屠宰月报 2026-06"),
    (f"{NASS_BASE}/sites/default/release-files/795912/lstk0526.zip", "lstk_202605.zip", "牲畜屠宰月报 2026-05"),
    (f"{NASS_BASE}/sites/default/release-files/795872/lstk0426.zip", "lstk_202604.zip", "牲畜屠宰月报 2026-04"),
    (f"{NASS_BASE}/sites/default/release-files/795748/catl0126.zip", "catl_202601.zip", "肉牛存栏半年报 2026-01"),
]


async def fetch_usa(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 USDA 下载 ERS + NASS 数据并写入源 DB。

    下载 ZIP/XLSX 文件到临时目录 → 解压 → 写入源 DB 文件列表记录。

    ERS 文件：验证 URL 可用性，不可用时记录 WARNING 并跳过（优雅降级）。
    NASS 文件：需要 USDA_NASS_API_KEY 环境变量，无则跳过并记录 WARNING。

    注意：ERS 的 XLSX 解析和 NASS ZIP 内 CSV 的导入由 import/ 模块处理，
    此 adapter 仅负责下载阶段。写入源 DB 的是文件元数据而非行数据。

    Args:
        source_db_path: 源 DB 路径（cattle_usa.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    import os as _os

    # 确保 .env / .env.local 已加载
    from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import _load_env

    _load_env()

    download_dir = Path(source_db_path).parent / "usda_downloads"
    download_dir.mkdir(parents=True, exist_ok=True)

    total_downloaded = 0
    total_skipped = 0
    total_errors = 0

    conn = sqlite3.connect(source_db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA foreign_keys=ON")

    # full_refresh: 清空已下载文件记录，强制重新下载
    if full_refresh:
        conn.execute("DELETE FROM _downloaded_files")
        conn.commit()
        logger.info("USDA: full_refresh enabled, cleared download history")

    # 确保文件记录表
    conn.execute("""
        CREATE TABLE IF NOT EXISTS _downloaded_files (
            source_key TEXT PRIMARY KEY,
            url TEXT,
            local_path TEXT,
            file_size INTEGER,
            downloaded_at TEXT,
            status TEXT
        )
    """)
    conn.commit()

    # ── 增量检查：12 小时内已获取则整体跳过（已有文件级去重作为兜底）──
    if not full_refresh:
        try:
            if should_skip_api_call(conn, "usa_adapter", min_interval_hours=12):
                logger.info("USDA: skipped due to recent fetch (< 12h)")
                conn.close()
                return {
                    "inserted": 0,
                    "skipped": len(ERS_FILES) + len(NASS_FILES),
                    "errors": 0,
                }
        except Exception as exc:
            logger.debug("USDA: should_skip_api_call error, fallback to full fetch: %s", exc)

    timeout = aiohttp.ClientTimeout(total=120)
    headers = {"User-Agent": "Mozilla/5.0", "Referer": "https://www.ers.usda.gov/"}

    # ── 检查 NASS API Key ──
    nass_api_key = _os.environ.get("USDA_NASS_API_KEY")
    if not nass_api_key:
        logger.warning(
            "USDA NASS: USDA_NASS_API_KEY environment variable not set, "
            "skipping all NASS downloads (graceful degradation)"
        )

    try:
        async with guarded_session(headers=headers, timeout=timeout) as session:
            # ── ERS 文件 ──
            for f in ERS_FILES:
                cur = conn.execute(
                    "SELECT status FROM _downloaded_files WHERE source_key=?",
                    (f["key"],),
                )
                row = cur.fetchone()
                if row and row[0] == "ok":
                    logger.debug("USDA ERS %s: already downloaded, skip", f["key"])
                    total_skipped += 1
                    continue

                logger.info("USDA ERS: downloading %s - %s", f["key"], f["desc"])
                try:
                    async with session.get(f["url"]) as resp:
                        if resp.status != 200:
                            logger.warning(
                                "USDA ERS %s: HTTP %d — URL may no longer be valid, skipping",
                                f["key"],
                                resp.status,
                            )
                            total_errors += 1
                            continue

                        content = await resp.read()

                    # 使用 urlparse 去除 URL 查询参数（?v=xxx），避免 Windows 非法文件名
                    from urllib.parse import urlparse

                    ext = Path(urlparse(f["url"]).path).suffix or ".bin"
                    local_path = download_dir / f"{f['key']}{ext}"
                    local_path.write_bytes(content)

                    conn.execute(
                        "INSERT OR REPLACE INTO _downloaded_files VALUES(?,?,?,?,datetime('now'),'ok')",
                        (f["key"], f["url"], str(local_path), len(content)),
                    )
                    conn.commit()
                    total_downloaded += 1
                    logger.info(
                        "USDA ERS %s: downloaded %d bytes → %s",
                        f["key"],
                        len(content),
                        local_path.name,
                    )
                    # 入库后删除缓存文件
                    try:
                        local_path.unlink(missing_ok=True)
                    except Exception as _e:
                        logger.warning(
                            "Swallowed exception (non-fatal, observability added): %s",
                            _e, exc_info=True,
                        )

                except Exception as exc:
                    logger.warning(
                        "USDA ERS %s: download failed, skipping (graceful degradation): %s",
                        f["key"],
                        exc,
                    )
                    total_errors += 1

            # ── NASS 报告 ──
            if not nass_api_key:
                logger.info("USDA NASS: skipping all NASS downloads (no API key)")
                total_skipped += len(NASS_FILES)
            else:
                for url, fname, desc in NASS_FILES:
                    cur = conn.execute(
                        "SELECT status FROM _downloaded_files WHERE source_key=?",
                        (fname,),
                    )
                    row = cur.fetchone()
                    if row and row[0] == "ok":
                        logger.debug("USDA NASS %s: already downloaded, skip", fname)
                        total_skipped += 1
                        continue

                    logger.info("USDA NASS: downloading %s - %s", fname, desc)
                    try:
                        async with session.get(url) as resp:
                            if resp.status == 401:
                                logger.warning(
                                    "USDA NASS %s: HTTP 401 — API key may be invalid, skipping",
                                    fname,
                                )
                                total_errors += 1
                                continue
                            if resp.status != 200:
                                logger.warning(
                                    "USDA NASS %s: HTTP %d — skipping",
                                    fname,
                                    resp.status,
                                )
                                total_errors += 1
                                continue

                            content = await resp.read()

                        local_path = download_dir / fname
                        local_path.write_bytes(content)

                        # 解压到下载目录
                        try:
                            with zipfile.ZipFile(io.BytesIO(content)) as zf:
                                zf.extractall(download_dir)
                        except Exception as exc:
                            logger.warning("USDA NASS %s: extract failed: %s", fname, exc)

                        conn.execute(
                            "INSERT OR REPLACE INTO _downloaded_files VALUES(?,?,?,?,datetime('now'),'ok')",
                            (fname, url, str(local_path), len(content)),
                        )
                        conn.commit()
                        total_downloaded += 1
                        logger.info(
                            "USDA NASS %s: downloaded %d bytes → %s",
                            fname,
                            len(content),
                            local_path.name,
                        )
                        # 入库后删除缓存文件
                        try:
                            local_path.unlink(missing_ok=True)
                        except Exception as _e:
                            logger.warning(
                                "Swallowed exception (non-fatal, observability added): %s",
                                _e, exc_info=True,
                            )

                    except Exception as exc:
                        logger.warning(
                            "USDA NASS %s: download failed, skipping (graceful degradation): %s",
                            fname,
                            exc,
                        )
                        total_errors += 1

    finally:
        # ── 记录获取元数据 ──
        try:
            _meta_last_date = get_last_date(conn, "_downloaded_files", "downloaded_at")
            record_fetch_meta(conn, "usa_adapter", last_date=_meta_last_date)
        except Exception as exc:
            logger.debug("USDA: record_fetch_meta failed: %s", exc)
        conn.close()

    logger.info(
        "USDA fetch complete: downloaded=%d, skipped=%d, errors=%d",
        total_downloaded,
        total_skipped,
        total_errors,
    )
    return {"inserted": total_downloaded, "skipped": total_skipped, "errors": total_errors}
