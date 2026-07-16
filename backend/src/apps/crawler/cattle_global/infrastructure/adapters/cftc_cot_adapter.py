"""CFTC COT 持仓报告采集适配器。

数据来源：CFTC Commitments of Traders (COT) Disaggregated Futures
频率：每周五下午发布，覆盖截止到周二的数据

活牛期货：commodity_code = "057" (Live Cattle, CSV中为 "057 " 含尾随空格)
育肥牛期货：commodity_code = "061" (Feeder Cattle, CSV中为 "061 " 含尾随空格)

输出表：cattle_climate.db / cftc_cot

2026-07-15 修复：
- CFTC 旧 URL (dea_fut_disaggregated_xls_2026.zip_data_csv.csv) → 404
- 改为新 URL (fut_disagg_txt_2026.zip) — ZIP 内包含 f_year.txt (CSV)
- 列名更新: Report_Date_as_MM_DD_YYYY → Report_Date_as_YYYY-MM-DD
- FuturesOnly_or_Combined → FutOnly_or_Combined
- CFTC commodity codes 修复：新格式为 3 字符 + 尾随空格 ("057 " → "057")
- FutOnly_or_Combined 值修复："FUT ONLY" → "FutOnly"
"""

from __future__ import annotations

import csv
import io
import logging
import sqlite3
import zipfile

import aiohttp

logger = logging.getLogger(__name__)

SOURCE = "cftc_cot"

# CFTC commodity codes in the new format are 3-char with trailing space
# ("057 " for Live Cattle, "061 " for Feeder Cattle)
# The adapter strips and matches against these canonical 3-char codes
CFTC_FUTURES = {
    "057": "Live Cattle",
    "061": "Feeder Cattle",
}

# CFTC 年度 CSV 下载 URL（ZIP 压缩包，内含 f_year.txt）
CFTC_ZIP_URL = "https://www.cftc.gov/files/dea/history/fut_disagg_txt_2026.zip"


async def fetch_cftc_cot(source_db_path: str) -> dict:
    """从 CFTC 下载 COT 持仓数据并写入源 DB。

    新流程：
    1. 下载 ZIP 压缩包
    2. 解压 f_year.txt
    3. 解析 CSV 并写入 cftc_cot 表

    Args:
        source_db_path: 源 DB 路径（cattle_climate.db）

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
    conn.commit()

    try:
        logger.info("CFTC COT: downloading %s", CFTC_ZIP_URL)

        timeout = aiohttp.ClientTimeout(total=60, connect=30)
        headers = {"User-Agent": "Mozilla/5.0 (compatible; cattle-global/1.0)"}

        async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
            async with session.get(CFTC_ZIP_URL) as resp:
                if resp.status != 200:
                    logger.error("CFTC COT: HTTP %d from %s", resp.status, CFTC_ZIP_URL)
                    conn.close()
                    return {"inserted": 0, "skipped": 0, "errors": 1}
                zip_data = await resp.read()

        # 解压 ZIP，读取 f_year.txt
        with zipfile.ZipFile(io.BytesIO(zip_data)) as zf:
            csv_filename = "f_year.txt"
            if csv_filename not in zf.namelist():
                # 回退：使用 ZIP 中第一个文件
                csv_filename = zf.namelist()[0]
                logger.info("CFTC COT: using %s from ZIP", csv_filename)
            csv_text = zf.read(csv_filename).decode("utf-8", errors="replace")

        logger.info("CFTC COT: downloaded ZIP (%d bytes), CSV (%d chars)", len(zip_data), len(csv_text))

        # 解析 CSV
        reader = csv.DictReader(io.StringIO(csv_text))

        count = 0
        seen = set()

        for row in reader:
            # 只处理活牛和育肥牛
            # CFTC commodity codes are 3-char with trailing space: "057 ", "061 "
            comm_code = row.get("CFTC_Commodity_Code", "").strip().strip('"')
            if comm_code not in CFTC_FUTURES:
                continue

            # 只处理 "FutOnly" 行（不是 "FutPlusOption" 合并行）
            fut_opt = row.get("FutOnly_or_Combined", "").strip().strip('"')
            if fut_opt != "FutOnly":
                continue

            # 新版格式：Report_Date_as_YYYY-MM-DD (已是 ISO 格式)
            report_date = row.get("Report_Date_as_YYYY-MM-DD", "").strip().strip('"')
            if not report_date:
                continue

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
                    get_float("M_Money_Positions_Spread_All"),
                    get_float("Other_Rept_Positions_Long_All"),
                    get_float("Other_Rept_Positions_Short_All"),
                    get_float("Tot_Rept_Positions_Long_All"),
                    get_float("Tot_Rept_Positions_Short_All"),
                    get_float("Conc_Gross_LE_4_TDR_Long_All"),
                    get_float("Conc_Gross_LE_4_TDR_Short_All"),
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
