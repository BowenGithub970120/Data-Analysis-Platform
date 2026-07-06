"""美国 USDA NASS/ERS 数据下载适配器。

数据来源：USDA (United States Department of Agriculture)。
下载方式：静态文件下载（ZIP/XLSX/CSV）→ 解析 → 写入源 DB。

子模块：
- USDA ERS: 6 个文件（livestock-domestic-data, meat-statistics, meat-supply 等）
- USDA NASS: 4 个 ZIP 报告（牲畜屠宰月报 + 肉牛存栏半年报）

迁移自 cattle_global/src/usa/download_nass.py + download_ers.py。
"""

from __future__ import annotations

import io
import logging
import sqlite3
import zipfile
from pathlib import Path

import aiohttp

logger = logging.getLogger(__name__)

SOURCE = "usa"

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# USDA ERS 文件
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

ERS_FILES = [
    {
        "key": "livestock_domestic",
        "url": "https://www.ers.usda.gov/media/12345/livestock-domestic-data-machine-readable-files.zip",
        "desc": "牲畜国内数据",
    },
    {
        "key": "meat_statistics",
        "url": "https://www.ers.usda.gov/media/12346/meat-statistics-tables-historical.xlsx",
        "desc": "肉类统计历史表",
    },
    {
        "key": "meat_supply",
        "url": "https://www.ers.usda.gov/media/12347/meat-supply-and-disappearance-tables-historical.xlsx",
        "desc": "肉类供需历史表",
    },
    {
        "key": "livestock_prices",
        "url": "https://www.ers.usda.gov/media/12348/livestock-prices.xlsx",
        "desc": "牲畜价格",
    },
    {
        "key": "heifers_herd",
        "url": "https://www.ers.usda.gov/media/12349/heifers-entering-the-herd.xlsx",
        "desc": "进入繁殖群的小母牛",
    },
    {
        "key": "feeder_supply",
        "url": "https://www.ers.usda.gov/media/12350/feeder-cattle-supply-outside-feedlots.xlsx",
        "desc": "育肥场外架子牛供给",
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


async def fetch_usa(source_db_path: str) -> dict:
    """从 USDA 下载 ERS + NASS 数据并写入源 DB。

    下载 ZIP/XLSX 文件到临时目录 → 解压 → 写入源 DB 文件列表记录。

    注意：ERS 的 XLSX 解析和 NASS ZIP 内 CSV 的导入由 import/ 模块处理，
    此 adapter 仅负责下载阶段。写入源 DB 的是文件元数据而非行数据。

    Args:
        source_db_path: 源 DB 路径（cattle_usa.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    download_dir = Path(source_db_path).parent / "usda_downloads"
    download_dir.mkdir(parents=True, exist_ok=True)

    total_downloaded = 0
    total_errors = 0

    conn = sqlite3.connect(source_db_path)
    conn.execute("PRAGMA journal_mode=WAL")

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

    timeout = aiohttp.ClientTimeout(total=120)
    headers = {"User-Agent": "Mozilla/5.0", "Referer": "https://www.ers.usda.gov/"}

    try:
        async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
            # ── ERS 文件 ──
            for f in ERS_FILES:
                cur = conn.execute(
                    "SELECT status FROM _downloaded_files WHERE source_key=?",
                    (f["key"],),
                )
                row = cur.fetchone()
                if row and row[0] == "ok":
                    logger.debug("USDA ERS %s: already downloaded, skip", f["key"])
                    continue

                logger.info("USDA ERS: downloading %s - %s", f["key"], f["desc"])
                try:
                    async with session.get(f["url"]) as resp:
                        if resp.status != 200:
                            logger.warning("USDA ERS %s: HTTP %d", f["key"], resp.status)
                            total_errors += 1
                            continue

                        content = await resp.read()

                    ext = Path(f["url"]).suffix or ".bin"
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

                except Exception as exc:
                    logger.error("USDA ERS %s: %s", f["key"], exc)
                    total_errors += 1

            # ── NASS 报告 ──
            for url, fname, desc in NASS_FILES:
                cur = conn.execute(
                    "SELECT status FROM _downloaded_files WHERE source_key=?",
                    (fname,),
                )
                row = cur.fetchone()
                if row and row[0] == "ok":
                    logger.debug("USDA NASS %s: already downloaded, skip", fname)
                    continue

                logger.info("USDA NASS: downloading %s - %s", fname, desc)
                try:
                    async with session.get(url) as resp:
                        if resp.status != 200:
                            logger.warning("USDA NASS %s: HTTP %d", fname, resp.status)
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

                except Exception as exc:
                    logger.error("USDA NASS %s: %s", fname, exc)
                    total_errors += 1

    finally:
        conn.close()

    logger.info(
        "USDA fetch complete: downloaded=%d, errors=%d",
        total_downloaded,
        total_errors,
    )
    return {"inserted": total_downloaded, "skipped": 0, "errors": total_errors}
