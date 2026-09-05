"""修复 canada 采集 checkpoint 的增量列与 last_key。

背景：CanadaCollector 默认增量列 "date" 在无 date 列的表上被 SQLite 当字符串字面量返回，
导致 checkpoint incremental_column='date'、last_key='date'（脏值），并引发 FUTURE DATE 误报。
现按每表真实日期列修正：StatCan 表 REF_DATE / AAFC 周度 end_dt / AAFC 月度 month。
"""
import sqlite3
import sys

sys.path.insert(0, r"c:\Users\Scarcity\Desktop\Data-analysis")

from backend.core.config import settings

CANADA_DB = str(settings.DB_PATHS["canada"])
UNIFIED_DB = r"c:\Users\Scarcity\Desktop\Data-analysis\data\app\unified.db"

# 每表增量列
TABLE_INC_COL = {
    "cattle_inventory": "REF_DATE",
    "cattle_supply_disp": "REF_DATE",
    "cattle_farm_meat_prod": "REF_DATE",
    "livestock_value_head": "REF_DATE",
    "farm_prices": "REF_DATE",
    "frozen_meat_stocks": "REF_DATE",
    "cattle_beef_trade": "REF_DATE",
    "canada_federal_slaughter_weekly": "end_dt",
    "canada_federal_slaughter_monthly": "month",
}


def fix_db(db_path: str, is_unified: bool) -> None:
    conn = sqlite3.connect(db_path)
    conn.text_factory = str
    # 确认表存在
    has_tbl = conn.execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='crawl_checkpoint'"
    ).fetchone()[0]
    if not has_tbl:
        print(f"{db_path}: no crawl_checkpoint table, skip")
        conn.close()
        return

    # 从源 DB 读真实 max（unified.db 无源表，需从 cattle_canada.db 读取）
    src_conn = sqlite3.connect(CANADA_DB)
    src_conn.text_factory = str

    for table, inc_col in TABLE_INC_COL.items():
        try:
            max_val = src_conn.execute(f'SELECT MAX("{inc_col}") FROM "{table}"').fetchone()[0]
        except Exception as e:
            print(f"  {table}: read max err {e}")
            continue
        if max_val is None:
            print(f"  {table}: no data, skip")
            continue
        if is_unified:
            cols = [r[1] for r in conn.execute("PRAGMA table_info(crawl_checkpoint)").fetchall()]
            if "incremental_column" not in cols:
                conn.execute("ALTER TABLE crawl_checkpoint ADD COLUMN incremental_column TEXT DEFAULT 'date'")
        conn.execute(
            "UPDATE crawl_checkpoint SET incremental_column=?, last_key=? "
            "WHERE source_name='canada' AND table_name=?",
            (inc_col, str(max_val), table),
        )
        print(f"  {table}: inc_col={inc_col} last_key={max_val!r}")
    src_conn.close()
    conn.commit()
    conn.close()


print(f"=== fixing {CANADA_DB} ===")
fix_db(CANADA_DB, is_unified=False)
print(f"=== fixing {UNIFIED_DB} ===")
fix_db(UNIFIED_DB, is_unified=True)
print("done")
