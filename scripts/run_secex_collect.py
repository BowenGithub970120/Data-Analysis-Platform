"""巴西SECEX全量采集脚本（防429版）。

延迟策略：
  - 正常请求间隔: 随机 35-55 秒（避免模式化被限流）
  - 遇到 429: 等待 120 秒后重试，最多 3 次
  - 其他错误: 等待 60 秒后重试

断点续传：通过 fetch_state 表跳过已完成的切片。
"""

from __future__ import annotations

import asyncio
import logging
import os
import random
import sys
import time
from pathlib import Path

# 确保项目根目录在 sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(PROJECT_ROOT / "logs" / "secex_collect.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger("secex_collect")

SOURCE_DB = str(PROJECT_ROOT / "data" / "cattle_global" / "cattle_brazil.db")

# 正常延迟范围（秒）
DELAY_MIN = 90
DELAY_MAX = 120
# 429 冷却时间（秒）
RATE_LIMIT_COOLDOWN = 300
# 最大重试次数
MAX_RETRIES = 3


async def main():
    """主采集流程。"""
    import sqlite3

    import aiohttp
    import pandas as pd

    from backend.src.apps.crawler.cattle_global.infrastructure.adapters.brazil_secex import (
        _METRICS_EXPORT,
        _METRICS_IMPORT,
        _RENAME_MAP,
        BASE_URL,
        CATTLE_NCM8,
        _upsert_row,
    )

    start_year = 2018
    end_year = 2020  # 先跑三年验证可行性

    # 计算总切片数
    total_slices = (end_year - start_year + 1) * 12 * len(CATTLE_NCM8) * 2
    logger.info("=" * 60)
    logger.info("巴西SECEX全量采集启动")
    logger.info(f"年份范围: {start_year}-{end_year}")
    logger.info(f"NCM编码: {len(CATTLE_NCM8)} 个")
    logger.info(f"总切片数: {total_slices}")
    logger.info(f"延迟策略: {DELAY_MIN}-{DELAY_MAX}s 随机, 429→{RATE_LIMIT_COOLDOWN}s")
    logger.info(f"数据库: {SOURCE_DB}")
    logger.info("=" * 60)

    # 初始化 DB
    os.makedirs(os.path.dirname(SOURCE_DB), exist_ok=True)
    conn = sqlite3.connect(SOURCE_DB)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT,
            PRIMARY KEY (source, dataset, slice_key)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS secex_trade (
            ncm TEXT, hs6 TEXT, state_es TEXT, transport_es TEXT,
            customs_office_es TEXT, country_es TEXT, flow_es TEXT, flow_zh TEXT,
            year INTEGER, month INTEGER, period TEXT,
            value_usd REAL, weight_kg REAL, qty_stat REAL,
            freight_usd REAL, insurance_usd REAL, row_hash TEXT
        )
    """)
    conn.commit()

    # 先统计已完成的切片
    completed = conn.execute(
        "SELECT COUNT(*) FROM fetch_state WHERE source='secex_brazil' AND dataset='general' AND completed=1"
    ).fetchone()[0]
    logger.info(f"已完成切片: {completed}/{total_slices}")

    # 创建 HTTP 客户端（aiohttp session）
    connector = aiohttp.TCPConnector(limit=1)  # 单连接，避免并发触发限流
    async with aiohttp.ClientSession(
        connector=connector,
        timeout=aiohttp.ClientTimeout(total=60),
        headers={
            "Referer": "https://comexstat.mdic.gov.br/",
            "Origin": "https://comexstat.mdic.gov.br",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        },
    ) as session:
        total_inserted = 0
        total_skipped = 0
        total_errors = 0
        slice_count = 0
        rate_limited_count = 0
        start_time = time.time()

        for yr in range(start_year, end_year + 1):
            for mo in range(1, 13):
                for ncm in CATTLE_NCM8:
                    for flow in ("export", "import"):
                        slice_key = f"{yr}|{mo:02d}|{flow}|{ncm}"
                        slice_count += 1

                        # 断点检查
                        cur = conn.execute(
                            "SELECT completed FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
                            ("secex_brazil", "general", slice_key),
                        )
                        fs_row = cur.fetchone()
                        if fs_row and fs_row[0]:
                            total_skipped += 1
                            continue

                        # --- API 请求（带重试）---
                        for attempt in range(1, MAX_RETRIES + 1):
                            try:
                                period_str = f"{yr}-{mo:02d}"
                                metrics = _METRICS_EXPORT if flow == "export" else _METRICS_IMPORT

                                async with session.post(
                                    f"{BASE_URL}/general",
                                    json={
                                        "flow": flow,
                                        "monthDetail": True,
                                        "period": {"from": period_str, "to": period_str},
                                        "filters": [{"filter": "ncm", "values": [ncm]}],
                                        "details": ["ncm", "country", "state", "via", "urf"],
                                        "metrics": metrics,
                                    },
                                ) as resp:
                                    if resp.status == 429:
                                        rate_limited_count += 1
                                        logger.warning(
                                            "429 Rate Limited! slice=%s (attempt %d/%d), cooling %ds...",
                                            slice_key,
                                            attempt,
                                            MAX_RETRIES,
                                            RATE_LIMIT_COOLDOWN,
                                        )
                                        await asyncio.sleep(RATE_LIMIT_COOLDOWN)
                                        continue  # retry

                                    if resp.status != 200:
                                        logger.warning(
                                            "HTTP %d on slice=%s (attempt %d/%d)",
                                            resp.status,
                                            slice_key,
                                            attempt,
                                            MAX_RETRIES,
                                        )
                                        await asyncio.sleep(60)
                                        continue

                                    payload = await resp.json()
                                    rows = payload.get("data", {}).get("list", [])
                                    break  # success, exit retry loop

                            except asyncio.TimeoutError:
                                logger.warning("Timeout on slice=%s (attempt %d/%d)", slice_key, attempt, MAX_RETRIES)
                                await asyncio.sleep(60)
                            except Exception as e:
                                logger.warning(
                                    "Error on slice=%s (attempt %d/%d): %s", slice_key, attempt, MAX_RETRIES, e
                                )
                                await asyncio.sleep(60)
                        else:
                            # 所有重试耗尽
                            logger.error("FAILED after %d retries: %s", MAX_RETRIES, slice_key)
                            conn.execute(
                                "INSERT INTO fetch_state(source,dataset,slice_key,completed,row_count,updated_at) "
                                "VALUES(?,?,?,0,0,datetime('now')) "
                                "ON CONFLICT(source,dataset,slice_key) DO UPDATE SET completed=0,updated_at=datetime('now')",
                                ("secex_brazil", "general", slice_key),
                            )
                            conn.commit()
                            total_errors += 1
                            continue

                        # --- 处理响应 ---
                        if not rows:
                            conn.execute(
                                "INSERT INTO fetch_state(source,dataset,slice_key,completed,row_count,updated_at) "
                                "VALUES(?,?,?,1,0,datetime('now')) "
                                "ON CONFLICT(source,dataset,slice_key) DO UPDATE SET completed=1,row_count=0,updated_at=datetime('now')",
                                ("secex_brazil", "general", slice_key),
                            )
                            conn.commit()
                            total_skipped += 1
                        else:
                            df = pd.DataFrame(rows)
                            df = df.rename(columns={k: v for k, v in _RENAME_MAP.items() if k in df.columns})
                            df["period"] = df["year"].astype(str) + "-" + df["month"].astype(str).str.zfill(2)
                            if "ncm" in df.columns:
                                df["hs6"] = df["ncm"].str[:6]
                            else:
                                df["hs6"] = ""
                            df["flow_es"] = flow
                            df["flow_zh"] = "出口" if flow == "export" else "进口"

                            n = 0
                            for _, row in df.iterrows():
                                record = {
                                    "ncm": row.get("ncm"),
                                    "hs6": row.get("hs6"),
                                    "state_es": row.get("state_es"),
                                    "transport_es": row.get("transport_es"),
                                    "customs_office_es": row.get("customs_office_es"),
                                    "country_es": row.get("country_es"),
                                    "flow_es": row.get("flow_es"),
                                    "flow_zh": row.get("flow_zh"),
                                    "year": int(row.get("year", 0)),
                                    "month": int(row.get("month", 0)),
                                    "period": row.get("period"),
                                    "value_usd": row.get("value_usd"),
                                    "weight_kg": row.get("weight_kg"),
                                    "qty_stat": row.get("qty_stat"),
                                    "freight_usd": row.get("freight_usd"),
                                    "insurance_usd": row.get("insurance_usd"),
                                }
                                _upsert_row(conn, "secex_trade", record)
                                n += 1

                            conn.execute(
                                "INSERT INTO fetch_state(source,dataset,slice_key,completed,row_count,updated_at) "
                                "VALUES(?,?,?,1,?,datetime('now')) "
                                "ON CONFLICT(source,dataset,slice_key) DO UPDATE SET completed=1,row_count=?,updated_at=datetime('now')",
                                ("secex_brazil", "general", slice_key, n, n),
                            )
                            conn.commit()
                            total_inserted += n

                        # --- 进度报告 ---
                        elapsed = time.time() - start_time
                        done = total_inserted + total_skipped
                        if done > 0:
                            rate = done / elapsed
                            eta = (total_slices - completed - done) / rate if rate > 0 else 0
                            logger.info(
                                "进度: %d/%d (%.1f%%) | 新增=%d 跳过=%d 错误=%d | 429=%d | ETA=%.1fh",
                                done + completed,
                                total_slices,
                                (done + completed) / total_slices * 100,
                                total_inserted,
                                total_skipped,
                                total_errors,
                                rate_limited_count,
                                eta / 3600,
                            )

                        # --- 随机延迟 ---
                        delay = random.uniform(DELAY_MIN, DELAY_MAX)
                        await asyncio.sleep(delay)

    # --- 汇总 ---
    elapsed = time.time() - start_time
    conn.close()
    logger.info("=" * 60)
    logger.info("采集完成!")
    logger.info(f"总耗时: {elapsed / 3600:.1f} 小时")
    logger.info(f"新增行数: {total_inserted}")
    logger.info(f"跳过切片: {total_skipped}")
    logger.info(f"失败切片: {total_errors}")
    logger.info(f"429次数: {rate_limited_count}")
    logger.info("=" * 60)

    # 最终 DB 统计
    final_conn = sqlite3.connect(SOURCE_DB)
    total_rows = final_conn.execute("SELECT COUNT(*) FROM secex_trade").fetchone()[0]
    years = (
        final_conn.execute("SELECT DISTINCT strftime('%Y', date) as y FROM secex_trade ORDER BY y").fetchall()
        if total_rows > 0
        else []
    )
    logger.info(f"数据库总行数: {total_rows}")
    for y in years:
        yr_cnt = final_conn.execute(
            "SELECT COUNT(*) FROM secex_trade WHERE strftime('%Y', date)=?", (y[0],)
        ).fetchone()[0]
        logger.info(f"  {y[0]}: {yr_cnt} 行")
    final_conn.close()


if __name__ == "__main__":
    asyncio.run(main())
