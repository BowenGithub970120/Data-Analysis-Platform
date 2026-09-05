"""定向重采 report4 + report5（绕过全量卡点，从 2025-01 起增量），并清理 report4 历史 NULL 行。"""
import asyncio
import logging
import sqlite3
import sys
from datetime import date, timedelta

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
sys.path.insert(0, r"c:\Users\Scarcity\Desktop\Data-analysis")

import aiohttp

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.australia_mla import (  # noqa: E402
    connect,
    _migrate_fetch_state,
    _ensure_mla_tables,
    _migrate_report_unique_keys,
    _iter_report_params,
    _fetch_report_pages,
    _write_fetch_state_aggregated,
    REPORTS_V2,
    TO_DATE_LAG_DAYS,
)

SOURCE_DB = r"c:\Users\Scarcity\Desktop\Data-analysis\data\cattle_global\cattle_mla.db"


async def main():
    conn = connect(SOURCE_DB)
    conn.execute("PRAGMA foreign_keys=ON")
    _migrate_fetch_state(conn)
    _ensure_mla_tables(conn)
    _migrate_report_unique_keys(conn, SOURCE_DB)

    # 清理 report4 v1 表 report_date=NULL 的历史脏行（阻止 UPSERT 正确更新）
    # 校验表列后再删，避免误删
    cols4 = [r[1] for r in conn.execute("PRAGMA table_info(mla_report4_yardings)").fetchall()]
    if "report_date" in cols4:
        null_cnt = conn.execute("SELECT COUNT(*) FROM mla_report4_yardings WHERE report_date IS NULL OR report_date=''").fetchone()[0]
        print(f"[cleanup] mla_report4_yardings NULL report_date rows: {null_cnt}")
        conn.execute("DELETE FROM mla_report4_yardings WHERE report_date IS NULL OR report_date=''")
        conn.commit()

    today_str = (date.today() - timedelta(days=TO_DATE_LAG_DAYS)).isoformat()
    from_date = "2025-01-01"
    to_date = today_str

    timeout = aiohttp.ClientTimeout(total=120)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        for report in REPORTS_V2:
            if report["id"] not in (4, 5):
                continue
            rpt_name = report["name"]
            date_field = report["date_field"]
            print(f"\n===== report{report['id']} {rpt_name} (from {from_date} to {to_date}) =====")
            agg = 0
            agg_last = None
            err_total = 0
            async for params, label in _iter_report_params(report, conn, from_date, to_date, session):
                result = await _fetch_report_pages(session, conn, report["id"], rpt_name, params, label, date_field)
                agg += result["inserted"]
                err_total += result["errors"]
                print(f"  {label}: inserted={result['inserted']} errors={result['errors']} last={result.get('last_data_date')}")
                if result.get("last_data_date"):
                    if agg_last is None or result["last_data_date"] > agg_last:
                        agg_last = result["last_data_date"]
                await asyncio.sleep(1.3)
            _write_fetch_state_aggregated(conn, report["id"], from_date, to_date, agg, err_total, agg_last)
            print(f"  [DONE] report{report['id']} inserted={agg} errors={err_total} agg_last={agg_last}")
    conn.close()


if __name__ == "__main__":
    asyncio.run(main())