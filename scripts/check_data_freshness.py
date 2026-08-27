"""扫描 cattle_global 所有数据库，找出数据过期的表"""

import os
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DB_DIR = PROJECT_ROOT / "data" / "cattle_global"
NOW = datetime.now()
ONE_YEAR_AGO = NOW - timedelta(days=365)
TWO_YEARS_AGO = NOW - timedelta(days=730)

DATE_COLS = [
    "date",
    "period",
    "periodo",
    "fecha",
    "year",
    "año",
    "year_month",
    "month",
    "mes",
    "ano",
    "updated_at",
    "crawled_at",
    "timestamp",
    "data_date",
    "report_date",
    "week_ending",
    "date_iso",
]


def find_date_col(cursor, table):
    cursor.execute(f"PRAGMA table_info('{table}')")
    cols = [row[1].lower() for row in cursor.fetchall()]
    for col in cols:
        if col in DATE_COLS:
            return col
    for col in cols:
        for dc in DATE_COLS:
            if dc in col:
                return col
    return None


def parse_date(val):
    if val is None:
        return None
    s = str(val).strip()
    if not s:
        return None
    if s.isdigit():
        n = int(s)
        if 1900 <= n <= 2100:
            return datetime(n, 1, 1)
        return None
    for fmt in [
        "%Y-%m-%d",
        "%Y-%m",
        "%Y/%m/%d",
        "%Y/%m",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
        "%d/%m/%Y",
        "%m/%d/%Y",
        "%Y%m%d",
    ]:
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    if len(s) >= 7 and s[4] == "-":
        try:
            return datetime.strptime(s[:7], "%Y-%m")
        except ValueError:
            pass
    return None


def scan_db(db_path):
    results = []
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [row[0] for row in cursor.fetchall()]
        meta_tables = {
            "_meta_crawl",
            "_meta_table_info",
            "_meta_translation",
            "fetch_state",
            "import_log",
            "_downloaded_files",
        }
        data_tables = [t for t in tables if t not in meta_tables and not t.startswith("sqlite_")]

        for table in data_tables:
            date_col = find_date_col(cursor, table)
            if date_col is None:
                continue
            try:
                cursor.execute(
                    f'SELECT "{date_col}" FROM "{table}" '
                    f'WHERE "{date_col}" IS NOT NULL AND "{date_col}" != "" '
                    f'ORDER BY "{date_col}" DESC LIMIT 1'
                )
                row = cursor.fetchone()
                if row and row[0]:
                    latest_date = parse_date(row[0])
                    if latest_date:
                        row_count = cursor.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
                        results.append(
                            {
                                "table": table,
                                "date_col": date_col,
                                "latest": latest_date,
                                "row_count": row_count,
                                "age_days": (NOW - latest_date).days,
                            }
                        )
            except Exception:
                pass
        conn.close()
    except Exception as e:
        print(f"  ERROR scanning {db_path}: {e}")
    return results


def main():
    dbs = sorted([f for f in os.listdir(DB_DIR) if f.endswith(".db")])

    all_results = {}
    stale_tables = []
    very_stale_tables = []
    no_date_tables = {}

    for db_file in dbs:
        db_path = os.path.join(DB_DIR, db_file)
        db_name = db_file.replace(".db", "")
        print(f"Scanning {db_name}...")

        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        all_tables_list = [row[0] for row in cursor.fetchall()]
        conn.close()

        results = scan_db(db_path)
        all_results[db_name] = results

        for r in results:
            if r["age_days"] > 730:
                very_stale_tables.append((db_name, r))
            elif r["age_days"] > 365:
                stale_tables.append((db_name, r))

        meta_tables = {
            "_meta_crawl",
            "_meta_table_info",
            "_meta_translation",
            "fetch_state",
            "import_log",
            "_downloaded_files",
        }
        data_tables = [t for t in all_tables_list if t not in meta_tables and not t.startswith("sqlite_")]
        tables_with_dates = {r["table"] for r in results}
        no_date = [t for t in data_tables if t not in tables_with_dates]
        if no_date:
            no_date_tables[db_name] = no_date

    # === OUTPUT ===
    print()
    print("=" * 90)
    print("  Cattle Global 数据新鲜度检查报告")
    print(f"  检查时间: {NOW.strftime('%Y-%m-%d %H:%M')}")
    print(f"  一年前: {ONE_YEAR_AGO.strftime('%Y-%m-%d')}  两年前: {TWO_YEARS_AGO.strftime('%Y-%m-%d')}")
    print("=" * 90)

    print(f"\n{'数据源':<22} {'最新日期':<12} {'表名':<32} {'行数':>8}  {'天数':>6}  {'状态'}")
    print("-" * 95)

    for db_name in sorted(all_results.keys()):
        results = all_results[db_name]
        if not results:
            continue
        for r in sorted(results, key=lambda x: x["age_days"], reverse=True):
            if r["age_days"] > 730:
                status = "超期(>2年)"
            elif r["age_days"] > 365:
                status = "过期(>1年)"
            else:
                status = "正常"
            print(
                f"{db_name:<22} {r['latest'].strftime('%Y-%m-%d'):<12} {r['table']:<32} {r['row_count']:>8}  {r['age_days']:>5}d  {status}"
            )

    # === SUMMARY ===
    print()
    print("=" * 90)
    print("  过期数据汇总")
    print("=" * 90)

    if very_stale_tables:
        print(f"\n  超期 (>2年): {len(very_stale_tables)} 张表")
        for db_name, r in very_stale_tables:
            print(
                f"    {db_name}.{r['table']:<35} 最新: {r['latest'].strftime('%Y-%m-%d'):<12} 距今: {r['age_days']}天  ({r['row_count']}行)"
            )

    if stale_tables:
        print(f"\n  过期 (1-2年): {len(stale_tables)} 张表")
        for db_name, r in stale_tables:
            print(
                f"    {db_name}.{r['table']:<35} 最新: {r['latest'].strftime('%Y-%m-%d'):<12} 距今: {r['age_days']}天  ({r['row_count']}行)"
            )

    if no_date_tables:
        print(f"\n  无法识别日期列: {sum(len(v) for v in no_date_tables.values())} 张表")
        for db_name, tables in sorted(no_date_tables.items()):
            print(f"    {db_name}: {', '.join(tables)}")

    total_stale = len(stale_tables) + len(very_stale_tables)
    total_tables = sum(len(v) for v in all_results.values())
    print("\n  ---")
    print(f"  数据表总数: {total_tables}")
    print(f"  正常(≤1年): {total_tables - total_stale}")
    print(f"  过期(>1年): {total_stale} (其中超期>2年: {len(very_stale_tables)})")
    print("=" * 90)


if __name__ == "__main__":
    main()
