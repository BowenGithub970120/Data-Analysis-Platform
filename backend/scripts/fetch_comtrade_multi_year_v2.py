"""
Simple script: fetch comtrade_trade_by_partner for 2020-2024 (5 years).
Clears stale fetch_state entries first, then fetches year by year.
"""

import asyncio
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend" / "src"))

from apps.crawler.cattle_global.infrastructure.adapters.comtrade_adapter import (
    fetch_comtrade_by_partner,
)
from apps.crawler.cattle_global.infrastructure.adapters.db import get_db_path

# Config
YEARS = [2020, 2021, 2022, 2023, 2024]
REPORTERS = [124, 156, 826, 392, 76, 36, 554, 152]  # CA, CN, UK, JP, BR, AU, NZ, CL
HS_CODES = ["0201", "0202", "0206", "0401", "0402", "0405", "0406"]
FLOW_CODES = ["M", "X"]  # Import, Export

DELAY = 2.5  # seconds between API calls (UN Comtrade rate limit)

db_path = get_db_path()
print(f"DB: {db_path}")


def clear_stale_fetch_state():
    """Delete fetch_state entries with row_count=0 for non-v1 datasets."""
    conn = sqlite3.connect(db_path)
    cur = conn.execute("SELECT COUNT(*) FROM fetch_state WHERE source='comtrade' AND row_count=0")
    count = cur.fetchone()[0]
    print(f"Found {count} stale fetch_state entries (row_count=0)")

    if count > 0:
        conn.execute("DELETE FROM fetch_state WHERE source='comtrade' AND row_count=0")
        conn.commit()
        print(f"Deleted {count} stale entries")

    conn.close()


async def main():
    clear_stale_fetch_state()

    total_requests = len(YEARS) * len(REPORTERS) * len(HS_CODES) * len(FLOW_CODES)
    done = 0
    success = 0
    fail = 0

    print(f"\nStarting fetch: {total_requests} requests (delay={DELAY}s)")
    print(f"Years: {YEARS}")
    print(f"Reporters: {REPORTERS}")
    print(f"HS codes: {HS_CODES}")
    print(f"Flows: {FLOW_CODES}")
    print("-" * 60)

    start = time.time()

    for year in YEARS:
        for reporter in REPORTERS:
            for hs in HS_CODES:
                for flow in FLOW_CODES:
                    done += 1
                    try:
                        rows = await fetch_comtrade_by_partner(
                            reporter_code=reporter,
                            hs_code=hs,
                            flow_code=flow,
                            year=year,
                        )
                        if rows > 0:
                            success += 1
                            status = f"OK ({rows} rows)"
                        else:
                            fail += 1
                            status = "EMPTY"
                    except Exception as e:
                        fail += 1
                        status = f"ERR: {e!s}"[:60]

                    elapsed = time.time() - start
                    pct = done / total_requests * 100
                    eta = (elapsed / done) * (total_requests - done) if done > 0 else 0
                    print(
                        f"[{done:3d}/{total_requests} {pct:5.1f}%] "
                        f"R={reporter} HS={hs} {flow} Y={year} → {status} | "
                        f"ETA: {eta:.0f}s"
                    )

                    # Rate limit
                    if done < total_requests:
                        await asyncio.sleep(DELAY)

    elapsed = time.time() - start
    print("-" * 60)
    print(f"Done! {elapsed:.0f}s | Success: {success} | Fail: {fail} | Total: {done}")

    # Final count
    conn = sqlite3.connect(db_path)
    cur = conn.execute("SELECT year, COUNT(*) FROM comtrade_trade_by_partner GROUP BY year ORDER BY year")
    print("\nFinal data by year:")
    total = 0
    for y, c in cur:
        print(f"  {y}: {c} rows")
        total += c
    print(f"  TOTAL: {total} rows")
    conn.close()


if __name__ == "__main__":
    asyncio.run(main())
