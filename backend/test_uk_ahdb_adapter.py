"""UK AHDB Adapter 测试脚本。

验证 Adapter 能成功下载并解析 Weekly Deadweight Excel 文件，
打印前 5 行数据确认格式正确。测试完成后清理临时文件。
"""

from __future__ import annotations

import asyncio
import os
import sqlite3
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


async def test_weekly_deadweight():
    """测试 Weekly Deadweight 下载 + 解析 + 入库。"""
    print("=" * 60)
    print("UK AHDB Adapter — Integration Test")
    print("=" * 60)

    tmp_db_fd, tmp_db_path = tempfile.mkstemp(suffix=".db", prefix="cattle_uk_test_")
    os.close(tmp_db_fd)

    print(f"\n[1] Test DB: {tmp_db_path}")

    try:
        import aiohttp

        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.uk_ahdb import (
            _download_with_retry,
            _ensure_tables,
            _insert_deadweight,
            _parse_deadweight_regional,
        )

        conn = sqlite3.connect(tmp_db_path)
        _ensure_tables(conn)
        conn.close()

        print("[2] Tables created successfully")

        weekly_url = (
            "https://projectblue.blob.core.windows.net/media/Default/"
            "Market%20Intelligence/beef/D&A/Prices/Deadweight/"
            "Weekly%20deadweight%20cattle%20prices.xlsx"
        )

        print("[3] Downloading Weekly Deadweight Excel...")
        timeout = aiohttp.ClientTimeout(total=120)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            content = await _download_with_retry(session, weekly_url, "weekly_test")

        print(f"    Downloaded {len(content):,} bytes")

        tmp_xlsx_path = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tmp:
                tmp.write(content)
                tmp_xlsx_path = tmp.name

            print("[4] Parsing Excel file (regional series)...")
            rows = _parse_deadweight_regional(tmp_xlsx_path)

            print(f"    Parsed {len(rows)} rows total")

            if rows:
                # Show breed/region distribution
                breeds: dict[str, int] = {}
                regions: dict[str, int] = {}
                grades: dict[str, int] = {}
                for r in rows:
                    breeds[r["breed"]] = breeds.get(r["breed"], 0) + 1
                    regions[r["region"]] = regions.get(r["region"], 0) + 1
                    grades[r["europ_grade"]] = grades.get(r["europ_grade"], 0) + 1

                print("\n[5] Data distribution:")
                print(f"    Breeds: {breeds}")
                print(f"    Regions: {regions}")
                print(f"    Grades (top 10): {dict(sorted(grades.items(), key=lambda x: -x[1])[:10])}")

                print("\n[6] Sample data (first 5 rows):")
                print("-" * 90)
                print(f"{'date':<12} {'breed':<14} {'grade':<10} {'region':<6} {'price':>8} {'head_count':>10}")
                print("-" * 90)
                for r in rows[:5]:
                    price_str = f"{r['price_p_per_kg']:.2f}" if r["price_p_per_kg"] else "None"
                    head_str = str(r["head_count"]) if r["head_count"] else "None"
                    print(
                        f"{r['date']:<12} {r['breed']:<14} {r['europ_grade']:<10} "
                        f"{r['region']:<6} {price_str:>8} {head_str:>10}"
                    )

                # Write to test DB
                print("\n[7] Inserting into test DB...")
                conn = sqlite3.connect(tmp_db_path)
                count = _insert_deadweight(conn, rows, "weekly", "weekly_test")
                conn.close()
                print(f"    Inserted {count} rows")

                # Verify
                conn = sqlite3.connect(tmp_db_path)
                conn.row_factory = sqlite3.Row
                cur = conn.execute("SELECT COUNT(*) as cnt FROM uk_deadweight_prices")
                db_count = cur.fetchone()["cnt"]
                print(f"    DB row count: {db_count}")

                # Query samples
                cur2 = conn.execute(
                    "SELECT * FROM uk_deadweight_prices WHERE breed='STEER' AND europ_grade='ALL' LIMIT 3"
                )
                print("\n[8] DB query sample (STEER, ALL grade, first 3):")
                for row in cur2.fetchall():
                    print(
                        f"    date={row['date']}, region={row['region']}, "
                        f"price={row['price_p_per_kg']}, head={row['head_count']}"
                    )
                conn.close()

                print("\n[9] TEST PASSED ✓")
                return True
            else:
                print("\n[!] No rows parsed — check Excel format")
                return False

        finally:
            if tmp_xlsx_path and os.path.exists(tmp_xlsx_path):
                os.remove(tmp_xlsx_path)
                print("\n[10] Temp XLSX cleaned up")

    except Exception as e:
        print(f"\n[!] TEST FAILED: {e}")
        import traceback

        traceback.print_exc()
        return False

    finally:
        if os.path.exists(tmp_db_path):
            os.remove(tmp_db_path)
            print("[11] Test DB cleaned up")

    return False


if __name__ == "__main__":
    success = asyncio.run(test_weekly_deadweight())
    sys.exit(0 if success else 1)
