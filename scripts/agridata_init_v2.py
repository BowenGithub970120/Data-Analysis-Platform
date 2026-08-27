"""Agridata 数据初始化脚本 v2 —— 纯 aiohttp + sqlite3，无 adapter 依赖。

按年分批拉取，写入 cattle_europe.db。
"""

import asyncio
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path

import aiohttp

# 强制无缓冲输出
sys.stdout.reconfigure(line_buffering=True) if hasattr(sys.stdout, "reconfigure") else None

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DB_PATH = str(PROJECT_ROOT / "data" / "cattle_global" / "cattle_europe.db")
BASE_URL = "https://api.tech.ec.europa.eu/agrifood"
YEARS = list(range(2010, 2027))


def parse_date(ddmmyyyy: str) -> str:
    """dd/mm/yyyy → YYYY-MM-DD"""
    try:
        dt = datetime.strptime(ddmmyyyy, "%d/%m/%Y")
        return dt.strftime("%Y-%m-%d")
    except ValueError:
        return ddmmyyyy


def clean_price(raw: str) -> float | None:
    """'€178,63' → 178.63, '€1,234.56' → 1234.56"""
    if not raw:
        return None
    s = raw.replace("€", "").strip()
    # 逗号后正好 2 位数字 → 小数点
    import re

    if re.search(r",\d{2}$", s):
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(",", "")
    try:
        return float(s)
    except ValueError:
        return None


async def fetch_year(session: aiohttp.ClientSession, endpoint: str, year: int) -> list[dict]:
    """拉取单年全部数据。

    Agridata API 的分页参数不生效（每页返回全部数据），所以直接一次性拉取，
    不做分页循环。
    """
    url = f"{BASE_URL}{endpoint}"
    params = {
        "beginDate": f"01/01/{year}",
        "endDate": f"31/12/{year}",
    }

    for attempt in range(3):
        try:
            async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=180)) as resp:
                if resp.status == 429:
                    wait = 60 * (attempt + 1)
                    print(f"  [{year}] 429, waiting {wait}s (attempt {attempt + 1}/3)...")
                    await asyncio.sleep(wait)
                    continue
                if resp.status != 200:
                    text = await resp.text()
                    print(f"  [{year}] HTTP {resp.status}: {text[:200]}")
                    return []
                data = await resp.json()
                if not isinstance(data, list):
                    print(f"  [{year}] unexpected response type: {type(data).__name__}")
                    return []
                print(f"  [{year}] {len(data)} rows")
                return data
        except asyncio.TimeoutError:
            print(f"  [{year}] timeout (attempt {attempt + 1}/3)")
        except Exception as e:
            print(f"  [{year}] error: {type(e).__name__}: {e}")

    return []


def insert_beef(conn: sqlite3.Connection, rows: list[dict]) -> int:
    """清洗 + 写入 agridata_beef_prices"""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS agridata_beef_prices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            member_state_code TEXT NOT NULL,
            member_state_name TEXT,
            product_category TEXT NOT NULL DEFAULT '',
            product_name TEXT NOT NULL DEFAULT '',
            begin_date TEXT NOT NULL,
            end_date TEXT,
            price REAL NOT NULL,
            price_currency TEXT DEFAULT 'EUR',
            price_unit TEXT DEFAULT '€/100Kg',
            week_number INTEGER,
            created_at TEXT DEFAULT (datetime('now')),
            UNIQUE(member_state_code, begin_date, product_category, product_name)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_beef_date ON agridata_beef_prices(begin_date)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_beef_country ON agridata_beef_prices(member_state_code)")

    count = 0
    for r in rows:
        price = clean_price(r.get("price", ""))
        if price is None:
            continue
        begin_date = parse_date(r.get("beginDate", ""))
        end_date_raw = r.get("endDate")
        end_date = parse_date(end_date_raw) if end_date_raw else None
        category = r.get("category", "")
        product_code = r.get("productCode", "")
        member_code = r.get("memberStateCode", "")
        member_name = r.get("memberStateName", "")
        week = r.get("weekNumber")

        try:
            conn.execute(
                """INSERT OR REPLACE INTO agridata_beef_prices
                   (member_state_code, member_state_name, product_category, product_name,
                    begin_date, end_date, price, price_currency, price_unit, week_number)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 'EUR', '€/100Kg', ?)""",
                (member_code, member_name, category, product_code, begin_date, end_date, price, week),
            )
            count += 1
        except Exception as e:
            print(f"  [WARN] beef insert error: {e} | row={r.get('memberStateCode')}/{r.get('beginDate')}")

    conn.commit()
    return count


def insert_cereal(conn: sqlite3.Connection, rows: list[dict]) -> int:
    """清洗 + 写入 agridata_cereal_prices"""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS agridata_cereal_prices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            member_state_code TEXT NOT NULL,
            member_state_name TEXT,
            product_name TEXT NOT NULL DEFAULT '',
            begin_date TEXT NOT NULL,
            end_date TEXT,
            price REAL NOT NULL,
            price_currency TEXT DEFAULT 'EUR',
            price_unit TEXT DEFAULT '€/tonne',
            market_name TEXT,
            stage_name TEXT,
            week_number INTEGER,
            created_at TEXT DEFAULT (datetime('now')),
            UNIQUE(member_state_code, begin_date, product_name, market_name, stage_name)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_cereal_date ON agridata_cereal_prices(begin_date)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_cereal_country ON agridata_cereal_prices(member_state_code)")

    count = 0
    for r in rows:
        price = clean_price(r.get("price", ""))
        if price is None:
            continue
        begin_date = parse_date(r.get("beginDate", ""))
        end_date_raw = r.get("endDate")
        end_date = parse_date(end_date_raw) if end_date_raw else None
        product_name = r.get("productName", r.get("productCode", ""))
        member_code = r.get("memberStateCode", "")
        member_name = r.get("memberStateName", "")
        market = r.get("marketName")
        stage = r.get("stageName")
        week = r.get("weekNumber")

        try:
            conn.execute(
                """INSERT OR REPLACE INTO agridata_cereal_prices
                   (member_state_code, member_state_name, product_name,
                    begin_date, end_date, price, price_currency, price_unit,
                    market_name, stage_name, week_number)
                   VALUES (?, ?, ?, ?, ?, ?, 'EUR', '€/tonne', ?, ?, ?)""",
                (member_code, member_name, product_name, begin_date, end_date, price, market, stage, week),
            )
            count += 1
        except Exception as e:
            print(f"  [WARN] cereal insert error: {e} | row={r.get('memberStateCode')}/{r.get('beginDate')}")

    conn.commit()
    return count


async def main():
    conn = sqlite3.connect(DB_PATH)

    # 删除旧表（确保 DDL 一致）
    for tbl in ["agridata_beef_prices", "agridata_cereal_prices"]:
        conn.execute(f'DROP TABLE IF EXISTS "{tbl}"')
        conn.commit()
        print(f"Dropped {tbl}")

    total_beef = 0
    total_cereal = 0
    t0 = time.time()

    async with aiohttp.ClientSession() as session:
        # === Beef ===
        for year in YEARS:
            print(f"\n=== Beef {year} ===")
            rows = await fetch_year(session, "/api/beef/prices", year)
            if rows:
                n = insert_beef(conn, rows)
                total_beef += n
                print(f"  → inserted {n} rows (total beef: {total_beef})")
            await asyncio.sleep(1.5)

        # === Cereal ===
        for year in YEARS:
            print(f"\n=== Cereal {year} ===")
            rows = await fetch_year(session, "/api/cereal/prices", year)
            if rows:
                n = insert_cereal(conn, rows)
                total_cereal += n
                print(f"  → inserted {n} rows (total cereal: {total_cereal})")
            await asyncio.sleep(1.5)

    conn.close()

    elapsed = time.time() - t0
    print(f"\n{'=' * 50}")
    print(f"DONE in {elapsed:.0f}s")
    print(f"Beef: {total_beef} rows")
    print(f"Cereal: {total_cereal} rows")
    print(f"{'=' * 50}")


if __name__ == "__main__":
    asyncio.run(main())
