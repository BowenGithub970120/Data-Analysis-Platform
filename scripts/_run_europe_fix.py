"""临时脚本：针对修复后的 euro_price_idx / comext_beef_trade 做全量采集验证。
用法: python scripts/_run_europe_fix.py
跑完后可删除此脚本。
"""
import asyncio, sys
sys.path.insert(0, ".")

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.eurostat_agri import fetch_eurostat_agri
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.eurostat_comext import fetch_eurostat_comext

DB = "data/cattle_global/cattle_europe.db"


async def main():
    print("=" * 60)
    print("[1/2] 采集 euro_price_idx (apri_pi_outa) ...")
    try:
        r = await fetch_eurostat_agri(DB, full_refresh=True)
        print(f"  Agri 结果: inserted={r['inserted']} skipped={r['skipped']} errors={r['errors']}")
    except Exception as e:
        print(f"  Agri 失败: {e}")

    print("=" * 60)
    print("[2/2] 采集 comext_beef_trade (COMEXT) ...")
    try:
        r = await fetch_eurostat_comext(DB, full_refresh=True)
        print(f"  Comext 结果: inserted={r['inserted']} skipped={r['skipped']} errors={r['errors']}")
    except Exception as e:
        print(f"  Comext 失败: {e}")

    print("=" * 60)
    print("Done. 检查数据库: sqlite3 data/cattle_global/cattle_europe.db")
    print("  SELECT COUNT(*) FROM euro_price_idx;")
    print("  SELECT COUNT(*) FROM comext_beef_trade;")


asyncio.run(main())
