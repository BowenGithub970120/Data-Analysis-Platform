"""CFTC COT 持仓报告采集适配器。

数据来源：CFTC Commitments of Traders (COT) Disaggregated Futures
CSV下载：https://www.cftc.gov/dea/futures/disaggregated_fut.htm
频率：每周五下午发布，覆盖截止到周二的数据

活牛期货：commodity_code = "057642" (Live Cattle)
育肥牛期货：commodity_code = "061641" (Feeder Cattle)

输出表：cattle_climate.db / cftc_cot
"""

from __future__ import annotations

import csv
import io
import logging
import sqlite3
from typing import Any

import requests

logger = logging.getLogger(__name__)

SOURCE = "cftc_cot"

CFTC_FUTURES = {
    "057642": "Live Cattle",
    "061641": "Feeder Cattle",
}

# CFTC 年度CSV下载URL（当前年份累积数据）
CFTC_CSV_URL = "https://www.cftc.gov/files/dea/history/dea_fut_disaggregated_xls_2026.zip_data_csv.csv"


async def fetch_cftc_cot(source_db_path: str) -> dict:
    """从CFTC下载COT持仓数据并写入源DB。

    Args:
        source_db_path: 源DB路径（cattle_climate.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    total_inserted = 0
    total_skipped = 0
    total_errors = 0

    conn = sqlite3.connect(source_db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS cftc_cot (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            report_date TEXT NOT NULL,
            commodity_code TEXT NOT NULL,
            commodity_name TEXT,
            prod_merc_long REAL,
            prod_merc_short REAL,
            managed_money_long REAL,
            managed_money_short REAL,
            managed_money_spread REAL,
            other_rept_long REAL,
            other_rept_short REAL,
            total_long REAL,
            total_short REAL,
            conc_gross_le4_long REAL,
            conc_gross_se4_short REAL,
            UNIQUE(report_date, commodity_code)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT,
            PRIMARY KEY (source, dataset, slice_key)
        )
    """)
    conn.commit()

    try:
        logger.info("CFTC COT: downloading %s", CFTC_CSV_URL)
        resp = requests.get(CFTC_CSV_URL, timeout=60)
        if resp.status_code != 200:
            logger.error("CFTC COT: HTTP %d", resp.status_code)
            conn.close()
            return {"inserted": 0, "skipped": 1, "errors": 0}

        csv_text = resp.text
        reader = csv.DictReader(io.StringIO(csv_text))

        count = 0
        seen = set()

        for row in reader:
            # 只处理活牛和育肥牛
            comm_code = row.get("CFTC_Commodity_Code", "").strip().strip('"')
            if comm_code not in CFTC_FUTURES:
                continue

            # 只处理 "FUT ONLY" 行（不是 "FUT+OPT" 合并行）
            fut_opt = row.get("FuturesOnly_or_Combined", "").strip().strip('"')
            if fut_opt != "FUT ONLY":
                continue

            report_date = row.get("Report_Date_as_MM_DD_YYYY", "").strip().strip('"')
            if not report_date:
                continue

            try:
                parts = report_date.split("/")
                if len(parts) == 3:
                    yy = parts[2]
                    mm = parts[0].zfill(2)
                    dd = parts[1].zfill(2)
                    report_date = f"{yy}-{mm}-{dd}"
            except Exception:
                pass

            key = (report_date, comm_code)
            if key in seen:
                continue
            seen.add(key)

            def get_float(field: str) -> float | None:
                v = row.get(field, "").strip().strip('"').replace(",", "")
                if not v:
                    return None
                try:
                    return float(v)
                except (ValueError, TypeError):
                    return None

            conn.execute(
                """
                INSERT INTO cftc_cot
                (report_date, commodity_code, commodity_name,
                 prod_merc_long, prod_merc_short,
                 managed_money_long, managed_money_short, managed_money_spread,
                 other_rept_long, other_rept_short,
                 total_long, total_short,
                 conc_gross_le4_long, conc_gross_se4_short)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(report_date, commodity_code) DO UPDATE SET
                    commodity_name=excluded.commodity_name,
                    prod_merc_long=excluded.prod_merc_long,
                    prod_merc_short=excluded.prod_merc_short,
                    managed_money_long=excluded.managed_money_long,
                    managed_money_short=excluded.managed_money_short,
                    managed_money_spread=excluded.managed_money_spread,
                    other_rept_long=excluded.other_rept_long,
                    other_rept_short=excluded.other_rept_short,
                    total_long=excluded.total_long,
                    total_short=excluded.total_short,
                    conc_gross_le4_long=excluded.conc_gross_le4_long,
                    conc_gross_se4_short=excluded.conc_gross_se4_short
                """,
                (
                    report_date,
                    comm_code,
                    CFTC_FUTURES[comm_code],
                    get_float("Prod_Merc_Positions_Long_All"),
                    get_float("Prod_Merc_Positions_Short_All"),
                    get_float("M_Money_Positions_Long_All"),
                    get_float("M_Money_Positions_Short_All"),
                    get_float("M_Money_Spread_All"),
                    get_float("Other_Rept_Positions_Long_All"),
                    get_float("Other_Rept_Positions_Short_All"),
                    get_float("Tot_Rept_Positions_Long_All"),
                    get_float("Tot_Rept_Positions_Short_All"),
                    get_float("Conc_Gross_LE_4_TDR_Long_All"),
                    get_float("Conc_Gross_SE_4_TDR_Short_All"),
                ),
            )
            count += 1

        conn.commit()
        total_inserted = count
        logger.info("CFTC COT: %d rows inserted", count)

    except Exception as exc:
        logger.exception("CFTC COT: %s", exc)
        total_errors += 1

    finally:
        conn.close()

    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}
