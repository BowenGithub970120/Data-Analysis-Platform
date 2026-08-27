"""Sync fetch script for Canada (124) UN Comtrade data.
Uses urllib to avoid async buffer issues.
"""

import json
import sqlite3
import sys
import time
import urllib.request
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

COMT_URL = "https://comtradeapi.un.org/public/v1/preview/C/A/HS"
DB_PATH = Path(__file__).resolve().parent.parent / "data" / "cattle_global" / "cattle_comtrade.db"

HS_CODES = {
    "0202": "冻牛肉",
    "0201": "鲜冷牛肉",
    "0102": "活牛",
    "0206": "牛杂碎",
    "4101": "生牛皮",
    "160250": "加工牛肉",
    "0401": "鲜奶&奶油",
    "0402": "浓缩乳",
    "0405": "黄油",
    "0406": "奶酪",
}

REPORTER_CODE = 124
REPORTER_NAME = "加拿大"
YEARS = range(2000, 2026)
FLOWS = ("X", "M")
DELAY = 3.0  # seconds between requests

# Initial cooldown to let rate limit reset
INITIAL_COOLDOWN = 15  # seconds


def fetch_one(year: int, hs_code: str, flow: str) -> list:
    """Fetch one slice from UN Comtrade, return list of items."""
    params = f"reporterCode={REPORTER_CODE}&period={year}&cmdCode={hs_code}&flowCode={flow}&partnerCode=0"
    url = f"{COMT_URL}?{params}"

    for attempt in range(3):
        try:
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, timeout=30) as resp:
                if resp.status == 429:
                    print("  429 rate limit, waiting 5s...", flush=True)
                    time.sleep(5)
                    continue
                text = resp.read().decode()
                if not text.strip():
                    return []
                data = json.loads(text)
                return data.get("data", [])
        except urllib.error.HTTPError as e:
            if e.code == 429:
                print("  429 rate limit (HTTPError), waiting 5s...", flush=True)
                time.sleep(5)
                continue
            print(f"  HTTP {e.code} for {year} {hs_code} {flow}", flush=True)
            return []
        except Exception as e:
            print(f"  Error: {e}", flush=True)
            return []

    print(f"  Max retries for {year} {hs_code} {flow}", flush=True)
    return []


def main():
    print("Starting Canada comtrade fetch (sync)...", flush=True)
    print(
        f"Target: {len(YEARS)} years x {len(HS_CODES)} HS codes x {len(FLOWS)} flows = {len(YEARS) * len(HS_CODES) * len(FLOWS)} slices",
        flush=True,
    )
    print(f"Initial cooldown: {INITIAL_COOLDOWN}s to let rate limit reset...", flush=True)
    time.sleep(INITIAL_COOLDOWN)

    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("""CREATE TABLE IF NOT EXISTS fetch_state (
        source TEXT, dataset TEXT, slice_key TEXT,
        completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
        updated_at TEXT,
        PRIMARY KEY (source, dataset, slice_key)
    )""")
    conn.commit()

    inserted = skipped = errors = 0
    total = len(YEARS) * len(HS_CODES) * len(FLOWS)
    done = 0

    for year in YEARS:
        for hs_code, hs_name in HS_CODES.items():
            for flow in FLOWS:
                sid = f"{REPORTER_CODE}_{hs_code}_{flow}_{year}"
                done += 1

                # Check if already done
                cur = conn.execute(
                    "SELECT completed FROM fetch_state WHERE source='comtrade' AND dataset=? AND slice_key=?",
                    (sid, "v1"),
                ).fetchone()
                if cur and cur[0]:
                    skipped += 1
                    if skipped % 50 == 1:
                        print(f"  [{done}/{total}] SKIP batch... (skipped:{skipped})", flush=True)
                    continue

                items = fetch_one(year, hs_code, flow)
                for item in items:
                    conn.execute(
                        """INSERT OR REPLACE INTO comtrade_trade
                           (reporter_code,reporter_name,year,hs_code,hs_name,flow,qty_kg,value_usd)
                           VALUES(?,?,?,?,?,?,?,?)""",
                        (
                            REPORTER_CODE,
                            REPORTER_NAME,
                            year,
                            hs_code,
                            hs_name,
                            flow,
                            item.get("netWgt") or 0,
                            item.get("primaryValue") or 0,
                        ),
                    )
                    inserted += 1

                conn.execute(
                    "INSERT INTO fetch_state(source,dataset,slice_key,completed,row_count,updated_at) "
                    "VALUES('comtrade',?,?,1,?,datetime('now')) "
                    "ON CONFLICT(source,dataset,slice_key) DO UPDATE SET "
                    "completed=1, row_count=?, updated_at=datetime('now')",
                    (sid, "v1", len(items), len(items)),
                )
                conn.commit()

                status = "OK" if items else "EMPTY"
                print(
                    f"  [{done}/{total}] {status} {year} {hs_code}({hs_name}) {flow}: {len(items)} items  (total inserted:{inserted})",
                    flush=True,
                )

                time.sleep(DELAY)

    conn.close()

    print("\n=== DONE ===", flush=True)
    print(f"Inserted: {inserted}, Skipped: {skipped}, Errors: {errors}", flush=True)

    # Verify
    vconn = sqlite3.connect(str(DB_PATH))
    vcur = vconn.execute("SELECT COUNT(*) FROM comtrade_trade WHERE reporter_code=?", (REPORTER_CODE,))
    print(f"Canada rows in DB: {vcur.fetchone()[0]}", flush=True)
    vconn.close()


if __name__ == "__main__":
    main()
