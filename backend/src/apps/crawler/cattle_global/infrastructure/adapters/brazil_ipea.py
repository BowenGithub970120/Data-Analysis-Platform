"""巴西 IPEA Data API (OData v4) 数据获取适配器。

API: http://www.ipeadata.gov.br/api/odata4/
无需认证。

迁移自 cattle_global/src/brazil/。
"""

from __future__ import annotations

import asyncio
import logging
from datetime import date

import httpx

from backend.src.shared.core.ssrf import guarded_async_httpx_client
from backend.src.apps.crawler.infrastructure.db.connection_factory import connect

logger = logging.getLogger(__name__)

# IPEA OData v4 基地址（2026-12-01：上游强制 https，旧 http:// 会 308 永久重定向）
BASE_URL = "https://www.ipeadata.gov.br/api/odata4"

# 表名 → IPEA SERCODIGO 映射
IPEA_SERIES = {
    "ipea_abate12_abpebo12": "ABATE12_ABPEBO12",
    "ipea_abate12_abpebv12": "ABATE12_ABPEBV12",
    "ipea_abate12_abpeno12": "ABATE12_ABPENO12",
    "ipea_abate12_abpeva12": "ABATE12_ABPEVA12",
    "ipea_abate12_abqubo12": "ABATE12_ABQUBO12",
    "ipea_abate12_abqubv12": "ABATE12_ABQUBV12",
    "ipea_abate12_abquno12": "ABATE12_ABQUNO12",
    "ipea_abate12_abquva12": "ABATE12_ABQUVA12",
    "ipea_deral12_prbgo12": "DERAL12_PRBGO12",
    "ipea_ifs12_beefb12": "IFS12_BEEFB12",
}


async def fetch_brazil_ipea(source_db_path: str, full_refresh: bool = False) -> dict:
    """Fetch IPEA cattle-related series data.

    Args:
        source_db_path: 源 DB 路径（cattle_brazil.db）
        full_refresh: 是否全量刷新（忽略增量，插入所有数据）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    conn = connect(source_db_path)
    conn.execute("PRAGMA foreign_keys=ON")

    total_inserted = 0
    total_skipped = 0
    total_errors = 0

    async with guarded_async_httpx_client(timeout=60.0) as client:
        for table_name, sercodigo in IPEA_SERIES.items():
            try:
                # 确保表存在
                conn.execute(f"""
                    CREATE TABLE IF NOT EXISTS {table_name} (
                        refdate TEXT,
                        value   REAL
                    )
                """)
                conn.commit()

                # 获取最新 refdate（非 full_refresh 时用于增量过滤）
                last_refdate = None
                if not full_refresh:
                    cur = conn.execute(f"SELECT MAX(refdate) FROM {table_name}")
                    row = cur.fetchone()
                    if row and row[0]:
                        last_refdate = row[0]

                # 调用 IPEA API
                url = f"{BASE_URL}/ValoresSerie(SERCODIGO='{sercodigo}')"
                logger.debug("Fetching IPEA series: %s (%s)", table_name, sercodigo)
                response = await client.get(url, follow_redirects=True)
                response.raise_for_status()
                data = response.json()

                values = data.get("value", [])
                if not values:
                    logger.debug("IPEA series %s (%s): empty response", table_name, sercodigo)
                    continue

                inserted = 0
                skipped = 0

                for item in values:
                    raw_date = item.get("VALDATA", "")
                    raw_value = item.get("VALVALOR")

                    # 转换日期格式: "1975-01-01T00:00:00" → "1975-01-01"
                    if raw_date:
                        refdate = raw_date[:10]  # 取前 10 字符
                    else:
                        continue

                    # 增量模式：跳过已有日期的数据
                    if last_refdate and refdate <= last_refdate:
                        skipped += 1
                        continue

                    try:
                        conn.execute(
                            f"INSERT OR IGNORE INTO {table_name} (refdate, value) VALUES (?, ?)",
                            (refdate, raw_value),
                        )
                        if conn.total_changes > 0:
                            inserted += 1
                    except Exception:
                        logger.warning(
                            "IPEA insert failed: %s refdate=%s value=%s",
                            table_name, refdate, raw_value,
                            exc_info=True,
                        )

                conn.commit()

                total_inserted += inserted
                total_skipped += skipped

                # 新鲜度可观测性（2026-08-30 新增）：若上游最新值距今过旧，显式告警，
                # 区分"正常增量"与"上游滞后/疑似停更"，避免静默陈旧。
                if values:
                    fetched_max = max(
                        (v.get("VALDATA", "")[:10] for v in values if v.get("VALDATA")),
                        default="",
                    )
                    if fetched_max:
                        try:
                            gap = (date.today() - date.fromisoformat(fetched_max)).days
                            if gap > 120:
                                logger.warning(
                                    "IPEA %s (%s): upstream data STALE/LAGGING — latest available %s is %d days old "
                                    "(DB last=%s). IPEA 区域序列常有数月发布滞后；若持续超半年疑似停更需要注销序列。",
                                    table_name, sercodigo, fetched_max, gap, last_refdate,
                                )
                        except ValueError:
                            pass

                logger.info(
                    "IPEA %s (%s): %d inserted, %d skipped",
                    table_name, sercodigo, inserted, skipped,
                )

            except Exception as e:
                # 区分「上游暂时性不可用」(5xx / 429 / 网络超时) 与真实代码 bug。
                # 仅当【增量模式且库内已有该系列历史数据】时，将上游临时故障降级为 skipped：
                # 已有数据保留，本次仅未刷新，不应阻断整个巴西 fetch（与 CEPEA / B3 降级逻辑一致，
                # 避免 08-29 「静默掉数据」守卫误杀真实写入）。
                # 首次抓取(无历史)失败仍计 errors，确保真实缺失不被静默掩盖。
                is_transient_upstream = False
                if isinstance(e, httpx.HTTPStatusError):
                    status = e.response.status_code if e.response is not None else 0
                    # 3xx 重定向（308 Permanent Redirect）— 显式 follow_redirects=True 后不应出现，
                    # 若仍出现则视为上游暂态问题（如临时重定向链），降级为 skipped 保存量。
                    is_transient_upstream = (
                        status >= 500 or status == 429 or 300 <= status < 400
                    )
                elif isinstance(e, (httpx.TransportError, httpx.TimeoutException)):
                    is_transient_upstream = True

                if is_transient_upstream and last_refdate:
                    logger.warning(
                        "IPEA series %s (%s): transient upstream error (%s %s), "
                        "kept existing data (last=%s), treated as skipped",
                        table_name, sercodigo, type(e).__name__,
                        getattr(e.response, "status_code", ""), last_refdate,
                    )
                    total_skipped += 1
                else:
                    logger.warning(
                        "IPEA series %s (%s) failed", table_name, sercodigo, exc_info=True,
                    )
                    total_errors += 1

            # 限流：请求间隔 0.5s
            await asyncio.sleep(0.5)

    conn.close()
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


# ---------------------------------------------------------------------------
# __main__ 测试入口
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    db_path = sys.argv[1] if len(sys.argv) > 1 else "cattle_brazil.db"

    async def main():
        result = await fetch_brazil_ipea(db_path)
        print(f"Done: {result}")

    asyncio.run(main())
