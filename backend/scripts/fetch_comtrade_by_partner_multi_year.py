"""Run fetch_comtrade_by_partner() for multiple years.

Usage:
    python backend/scripts/fetch_comtrade_by_partner_multi_year.py

Defaults: 2019-2025 (7 years).
Set COMTRADE_YEARS env var to override, e.g. COMTRADE_YEARS=2020,2021,2022,2023

Before running, clears fetch_state entries with row_count=0 so they are retried.
"""

from __future__ import annotations

import asyncio
import logging
import os
import sqlite3
import sys

logger = logging.getLogger(__name__)
from pathlib import Path

# Ensure backend is importable
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.comtrade_adapter import (
    fetch_comtrade_by_partner,
)


def clear_empty_slices(db_path: str) -> int:
    """Delete fetch_state entries that were marked completed but had 0 rows."""
    conn = sqlite3.connect(db_path)
    cur = conn.execute(
        "DELETE FROM fetch_state WHERE source='comtrade' AND completed=1 AND row_count=0 AND dataset != 'v1'"
    )
    deleted = cur.rowcount
    conn.commit()
    conn.close()
    return deleted


async def main():
    years_str = os.environ.get("COMTRADE_YEARS", "2019,2020,2021,2022,2023,2024,2025")
    years = [int(y.strip()) for y in years_str.split(",")]

    source_db = str(ROOT / "data" / "cattle_global" / "cattle_comtrade.db")
    logger.info(f"DB: {source_db}")
    logger.info(f"Years: {years}")

    # Clear empty slices so they can be retried
    deleted = clear_empty_slices(source_db)
    logger.info(f"Cleared {deleted} empty fetch_state entries")

    grand_total = {"inserted": 0, "skipped": 0, "errors": 0}

    for year in years:
        logger.info(f"\n{'=' * 60}")
        logger.info(f"  Fetching year {year}...")
        logger.info(f"{'=' * 60}")
        result = await fetch_comtrade_by_partner(source_db, year=year)
        logger.warning(
            f"  Year {year}: inserted={result['inserted']}, skipped={result['skipped']}, errors={result['errors']}"
        )
        grand_total["inserted"] += result["inserted"]
        grand_total["skipped"] += result["skipped"]
        grand_total["errors"] += result["errors"]

    logger.info(f"\n{'=' * 60}")
    logger.info("  ALL DONE")
    print(
        f"  Total: inserted={grand_total['inserted']}, skipped={grand_total['skipped']}, errors={grand_total['errors']}"
    )
    logger.info(f"{'=' * 60}")


if __name__ == "__main__":
    asyncio.run(main())
