"""CFTC COT 持仓报告采集适配器。

数据来源：CFTC Commitments of Traders (COT) Reports
频率：每周五下午发布，覆盖截止到周二的数据

报告类型：
- Disaggregated Futures (fut_disagg): 按交易者类型拆分 (Producer/Merchant, Managed Money, Other)
- Legacy Futures (fut_legacy): 传统分类 (Commercial, Non-Commercial, Non-Reportable)
- Futures+Options Combined (FutPlusOption): 期货+期权合并持仓

活牛期货：commodity_code = "057" (Live Cattle)
育肥牛期货：commodity_code = "061" (Feeder Cattle)

输出表：cattle_usa.db / cftc_cot

2026-07-15 修复：
- CFTC 旧 URL → 404，改为新 URL (fut_disagg_txt_2026.zip)
- 列名更新 + commodity codes 修复

2026-07-22 增强：
- +FutPlusOption 合并行采集 (新增 report_type 字段区分 FutOnly/FutPlusOption)
- +Legacy COT 报告 (fut_legacy_txt) 并行采集
- +Open Interest 周变化 (open_interest, change_oi)
- DDL 含迁移逻辑: 新增列 + 更新 UNIQUE 约束
"""

from __future__ import annotations

import csv
import io
import logging
import sqlite3
import zipfile

import aiohttp

from backend.src.shared.core.ssrf import guarded_session
from backend.src.apps.crawler.cattle_global.infrastructure.shared.backup_guard import backup_db
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
    should_skip_api_call,
)

logger = logging.getLogger(__name__)

SOURCE = "cftc_cot"

# CFTC commodity codes
CFTC_FUTURES = {
    "057": "Live Cattle",
    "061": "Feeder Cattle",
}

# CFTC 年度 ZIP 下载 URL
CFTC_DISAGG_URL = "https://www.cftc.gov/files/dea/history/fut_disagg_txt_2026.zip"
CFTC_LEGACY_URL = "https://www.cftc.gov/files/dea/history/fut_legacy_txt_2026.zip"


async def fetch_cftc_cot(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 CFTC 下载 COT 持仓数据并写入源 DB。

    新流程：
    1. 下载 ZIP 压缩包
    2. 解压 f_year.txt
    3. 解析 CSV 并写入 cftc_cot 表

    Args:
        source_db_path: 源 DB 路径（cattle_usa.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    total_inserted = 0
    total_skipped = 0
    total_errors = 0

    conn = sqlite3.connect(source_db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA foreign_keys=ON")

    # full_refresh: 强制重新下载写入。数据表不清空——写入路径按
    # UNIQUE(report_date, commodity_code, report_type, source_report) 做
    # ON CONFLICT DO UPDATE（幂等 upsert），避免清表后灌数失败丢数据。
    if full_refresh:
        backup_db(source_db_path, "cftc_cot_full_refresh")
        logger.info("CFTC COT: full_refresh enabled, upsert overwrite")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS cftc_cot (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            report_date TEXT NOT NULL,
            commodity_code TEXT NOT NULL,
            commodity_name TEXT,
            report_type TEXT NOT NULL DEFAULT 'FutOnly',
            source_report TEXT NOT NULL DEFAULT 'disaggregated',
            prod_merc_long REAL,
            prod_merc_short REAL,
            managed_money_long REAL,
            managed_money_short REAL,
            managed_money_spread REAL,
            other_rept_long REAL,
            other_rept_short REAL,
            total_long REAL,
            total_short REAL,
            open_interest REAL,
            change_oi REAL,
            conc_gross_le4_long REAL,
            conc_gross_se4_short REAL,
            UNIQUE(report_date, commodity_code, report_type, source_report)
        )
    """)
    # 迁移：为旧表添加可能缺失的列
    _migrate_cftc_cot_schema(conn)
    conn.commit()

    try:
        # 增量检查：CFTC 每周五更新，12小时内不重复获取
        if not full_refresh:
            try:
                if should_skip_api_call(conn, "cftc_cot", min_interval_hours=12):
                    logger.info("CFTC COT: skipped (fetched within 12h)")
                    return {"inserted": 0, "skipped": 1, "errors": 0}
            except Exception as exc:
                logger.debug("CFTC COT: should_skip_api_call check failed (%s), proceeding", exc)

        timeout = aiohttp.ClientTimeout(total=60, connect=30)
        headers = {"User-Agent": "Mozilla/5.0 (compatible; cattle-global/1.0)"}

        async with guarded_session(timeout=timeout, headers=headers) as session:
            # 1. Disaggregated 报告 (FutOnly + FutPlusOption)
            total_inserted += await _fetch_cftc_zip(
                session, conn, CFTC_DISAGG_URL, "disaggregated"
            )
            # 2. Legacy 报告 (Commercial/Non-Commercial 分类)
            total_inserted += await _fetch_cftc_zip(
                session, conn, CFTC_LEGACY_URL, "legacy"
            )

        # 记录获取元数据
        try:
            last_date = get_last_date(conn, "cftc_cot", "report_date")
            row_count = conn.execute("SELECT COUNT(*) FROM cftc_cot").fetchone()[0]
            record_fetch_meta(conn, "cftc_cot", last_date=last_date, row_count=row_count)
        except Exception as exc:
            logger.debug("CFTC COT: record_fetch_meta failed: %s", exc)

    except Exception as exc:
        logger.exception("CFTC COT: %s", exc)
        total_errors += 1

    finally:
        conn.close()

    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


async def _fetch_cftc_zip(
    session: aiohttp.ClientSession,
    conn: sqlite3.Connection,
    url: str,
    source_report: str,
) -> int:
    """下载并解析一个 CFTC ZIP 文件，写入 cftc_cot 表。

    Args:
        session: aiohttp 会话
        conn: SQLite 连接
        url: CFTC ZIP 下载 URL
        source_report: 报告来源标识 ("disaggregated" | "legacy")

    Returns:
        成功写入的行数
    """
    logger.info("CFTC COT [%s]: downloading %s", source_report, url)

    # 增量：查询已有最新报告日期
    try:
        last_date = get_last_date(conn, "cftc_cot", "report_date")
    except Exception as exc:
        logger.debug("CFTC COT [%s]: get_last_date failed (%s), no incremental skip", source_report, exc)
        last_date = None

    async with session.get(url) as resp:
        if resp.status != 200:
            logger.warning("CFTC COT [%s]: HTTP %d", source_report, resp.status)
            return 0
        zip_data = await resp.read()

    with zipfile.ZipFile(io.BytesIO(zip_data)) as zf:
        csv_filename = "f_year.txt"
        if csv_filename not in zf.namelist():
            csv_filename = zf.namelist()[0]
            logger.info("CFTC COT [%s]: using %s from ZIP", source_report, csv_filename)
        csv_text = zf.read(csv_filename).decode("utf-8", errors="replace")

    logger.info(
        "CFTC COT [%s]: downloaded ZIP (%d bytes), CSV (%d chars)",
        source_report, len(zip_data), len(csv_text),
    )

    reader = csv.DictReader(io.StringIO(csv_text))
    count = 0
    seen = set()

    for row in reader:
        comm_code = row.get("CFTC_Commodity_Code", "").strip().strip('"')
        if comm_code not in CFTC_FUTURES:
            continue

        report_date = row.get("Report_Date_as_YYYY-MM-DD", "").strip().strip('"')
        if not report_date:
            continue

        # 增量跳过：已存在的旧报告日期（full_refresh 时表已清空，last_date 为 None）
        if last_date and report_date <= last_date:
            continue

        if source_report == "disaggregated":
            parsed = _parse_disaggregated_row(row, report_date, comm_code)
        else:
            parsed = _parse_legacy_row(row, report_date, comm_code)

        if parsed is None:
            continue

        # 采集 FutOnly 和 FutPlusOption 两种类型
        for report_type in ("FutOnly", "FutPlusOption"):
            row_data = parsed(report_type)
            if row_data is None:
                continue

            key = (report_date, comm_code, report_type, source_report)
            if key in seen:
                continue
            seen.add(key)

            conn.execute(
                """
                INSERT INTO cftc_cot
                (report_date, commodity_code, commodity_name, report_type, source_report,
                 prod_merc_long, prod_merc_short,
                 managed_money_long, managed_money_short, managed_money_spread,
                 other_rept_long, other_rept_short,
                 total_long, total_short, open_interest, change_oi,
                 conc_gross_le4_long, conc_gross_se4_short)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(report_date, commodity_code, report_type, source_report)
                DO UPDATE SET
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
                    open_interest=excluded.open_interest,
                    change_oi=excluded.change_oi,
                    conc_gross_le4_long=excluded.conc_gross_le4_long,
                    conc_gross_se4_short=excluded.conc_gross_se4_short
                """,
                (
                    report_date,
                    comm_code,
                    CFTC_FUTURES[comm_code],
                    report_type,
                    source_report,
                    row_data.get("prod_merc_long"),
                    row_data.get("prod_merc_short"),
                    row_data.get("managed_money_long"),
                    row_data.get("managed_money_short"),
                    row_data.get("managed_money_spread"),
                    row_data.get("other_rept_long"),
                    row_data.get("other_rept_short"),
                    row_data.get("total_long"),
                    row_data.get("total_short"),
                    row_data.get("open_interest"),
                    row_data.get("change_oi"),
                    row_data.get("conc_gross_le4_long"),
                    row_data.get("conc_gross_se4_short"),
                ),
            )
            count += 1

    conn.commit()
    logger.info("CFTC COT [%s]: %d rows inserted", source_report, count)
    return count


def _get_float(row: dict, field: str) -> float | None:
    """从 CSV 行中提取浮点值。"""
    v = row.get(field, "").strip().strip('"').replace(",", "")
    if not v:
        return None
    try:
        return float(v)
    except (ValueError, TypeError):
        return None


def _parse_disaggregated_row(
    row: dict, report_date: str, comm_code: str
) -> callable | None:
    """构建 Disaggregated 报告的解析闭包。

    返回一个函数: f(report_type: str) -> dict | None
    Disaggregated 报告列名: Prod_Merc_*, M_Money_*, Other_Rept_*
    """
    def parse(report_type: str) -> dict | None:
        fut_opt = row.get("FutOnly_or_Combined", "").strip().strip('"')
        expected = "FutOnly" if report_type == "FutOnly" else "FutPlusOption"
        if fut_opt != expected:
            return None

        return {
            "prod_merc_long": _get_float(row, "Prod_Merc_Positions_Long_All"),
            "prod_merc_short": _get_float(row, "Prod_Merc_Positions_Short_All"),
            "managed_money_long": _get_float(row, "M_Money_Positions_Long_All"),
            "managed_money_short": _get_float(row, "M_Money_Positions_Short_All"),
            "managed_money_spread": _get_float(row, "M_Money_Positions_Spread_All"),
            "other_rept_long": _get_float(row, "Other_Rept_Positions_Long_All"),
            "other_rept_short": _get_float(row, "Other_Rept_Positions_Short_All"),
            "total_long": _get_float(row, "Tot_Rept_Positions_Long_All"),
            "total_short": _get_float(row, "Tot_Rept_Positions_Short_All"),
            "open_interest": _get_float(row, "Open_Interest_All"),
            "change_oi": _get_float(row, "Change_in_Open_Interest_All"),
            "conc_gross_le4_long": _get_float(row, "Conc_Gross_LE_4_TDR_Long_All"),
            "conc_gross_se4_short": _get_float(row, "Conc_Gross_LE_4_TDR_Short_All"),
        }
    return parse


def _parse_legacy_row(
    row: dict, report_date: str, comm_code: str
) -> callable | None:
    """构建 Legacy COT 报告的解析闭包。

    Legacy 报告分类: Commercial (映射到 prod_merc), Non-Commercial (映射到 managed_money),
    Non-Reportable (映射到 other_rept)。

    注意: Legacy 报告没有 Spread 列，managed_money_spread 始终为 NULL。
    """
    def parse(report_type: str) -> dict | None:
        # Legacy 报告没有 FutOnly/FutPlusOption 区分
        if report_type != "FutOnly":
            return None

        # Legacy 列名映射:
        # Commercial → Producer/Merchant (prod_merc)
        # Non-Commercial → Managed Money
        # Non-Reportable → Other Reportables
        return {
            "prod_merc_long": _get_float(row, "Commercial_Long_All"),
            "prod_merc_short": _get_float(row, "Commercial_Short_All"),
            "managed_money_long": _get_float(row, "NonComm_Long_All"),
            "managed_money_short": _get_float(row, "NonComm_Short_All"),
            "managed_money_spread": _get_float(row, "NonComm_Spread_All"),
            "other_rept_long": _get_float(row, "NonRept_Long_All"),
            "other_rept_short": _get_float(row, "NonRept_Short_All"),
            "total_long": _get_float(row, "Tot_Rept_Positions_Long_All"),
            "total_short": _get_float(row, "Tot_Rept_Positions_Short_All"),
            "open_interest": _get_float(row, "Open_Interest_All"),
            "change_oi": _get_float(row, "Change_in_Open_Interest_All"),
            "conc_gross_le4_long": _get_float(row, "Conc_Gross_LE_4_TDR_Long_All"),
            "conc_gross_se4_short": _get_float(row, "Conc_Gross_LE_4_TDR_Short_All"),
        }
    return parse


def _migrate_cftc_cot_schema(conn: sqlite3.Connection) -> None:
    """为旧版 cftc_cot 表添加可能缺失的列 (report_type, source_report, open_interest, change_oi)。"""
    cur = conn.execute("PRAGMA table_info(cftc_cot)")
    existing_cols = {row[1] for row in cur.fetchall()}

    migrations = [
        ("report_type", "TEXT NOT NULL DEFAULT 'FutOnly'"),
        ("source_report", "TEXT NOT NULL DEFAULT 'disaggregated'"),
        ("managed_money_spread", "REAL"),
        ("open_interest", "REAL"),
        ("change_oi", "REAL"),
        ("conc_gross_le4_long", "REAL"),
        ("conc_gross_se4_short", "REAL"),
    ]

    for col_name, col_def in migrations:
        if col_name not in existing_cols:
            try:
                conn.execute(f"ALTER TABLE cftc_cot ADD COLUMN {col_name} {col_def}")  # nosec: col_name/col_def from hardcoded list
                logger.info("CFTC COT migration: added column %s", col_name)
            except Exception as exc:
                logger.warning("CFTC COT migration: failed to add column %s: %s", col_name, exc)
