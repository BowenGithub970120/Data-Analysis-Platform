"""针对性重采 report3/10（绕过 report4 全量卡点），验证 v1 表能否推进到 2026。"""
import asyncio
import logging
import sqlite3
import sys

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
sys.path.insert(0, r"c:\Users\Scarcity\Desktop\Data-analysis")

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.australia_mla import (  # noqa: E402
    connect,
    _migrate_fetch_state,
    _ensure_mla_tables,
    _migrate_report_unique_keys,
    _resolve_date_window,
    _iter_report_params,
    _fetch_report_pages,
    _write_fetch_state_aggregated,
    REPORTS_V2,
    TO_DATE_LAG_DAYS,
)
from datetime import date, timedelta

SOURCE_DB = r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_mla.db"


async def main():
    import aiohttp
    conn = connect(SOURCE_DB)
    conn.execute("PRAGMA foreign_keys=ON")
    _migrate_fetch_state(conn)
    _ensure_mla_tables(conn)
    _migrate_report_unique_keys(conn, SOURCE_DB)

    # 关键：删除 report3/10 的 fetch_state，强制全量窗口（from=2015-01-01）
    # 但全量很大。改为删除后手动设 last_data_date=2025-01-01 → from=2025-01-02
    # 这样只补2025以来数据即可到2026-08。
    today_str = (date.today() - timedelta(days=TO_DATE_LAG_DAYS)).isoformat()
    # 强制 3/10 从 2025-01-01 起（保留历史，推进最新）
    conn.execute("DELETE FROM fetch_state_v2 WHERE report_id IN (3, 10)")
    conn.commit()

    timeout = aiohttp.ClientTimeout(total=120)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        for report in REPORTS_V2:
            if report["id"] not in (3, 10):
                continue
            rpt_name = report["name"]
            date_field = report["date_field"]
            print(f"\n===== report{report['id']} {rpt_name} =====")
            # 手动窗口 from=2025-01-01 to=today
            from_date = "2025-01-01"
            to_date = today_str
            agg = 0
            agg_last = None
            async for params, label in _iter_report_params(report, conn, from_date, to_date, session):
                result = await _fetch_report_pages(session, conn, report["id"], rpt_name, params, label, date_field)
                agg += result["inserted"]
                print(f"  {label}: inserted={result['inserted']} errors={result['errors']} last={result.get('last_data_date')}")
                if result.get("last_data_date"):
                    if agg_last is None or result["last_data_date"] > agg_last:
                        agg_last = result["last_data_date"]
                await asyncio.sleep(1.5)
            _write_fetch_state_aggregated(conn, report["id"], from_date, to_date, agg, 0, agg_last)
            print(f"  [DONE] report{report['id']} inserted={agg} agg_last={agg_last}")
    conn.close()


if __name__ == "__main__":
    asyncio.run(main())