"""加拿大 AAFC 联邦屠宰数据采集适配器。

数据来源：AAFC Weekly Red Meat Slaughter (open.canada.ca)
采集方式：公开 HTTP CSV 下载（无需 VPN 代理）→ 解析 → 写入周度表 → 月度聚合
口径：联邦检验屠宰场，覆盖约 95% 全国屠宰量
"""

import csv
import io
import logging
import sqlite3

from backend.src.apps.crawler.cattle_global.infrastructure.shared.backup_guard import backup_db
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
)
from backend.src.apps.crawler.cattle_global.infrastructure.state_store import (
    migrate_fetch_state,
    write_fetch_state_v2,
)

logger = logging.getLogger(__name__)

AAFC_CSV_URL = "https://od-do.agr.gc.ca/WeeklyRedMeatSlaughter_AbattageAnimauxViandeRougeHebdomadaire.csv"

# 2026-12-04: od-do.agr.gc.ca TLS 指纹拦截（requests/aiohttp → SSLError）
# curl_cffi impersonate=chrome124 实测 → 200 OK（chrome131 timeout, chrome124 稳定）
_AAFC_IMPERSONATE = "chrome124"
_PROXY = "http://127.0.0.1:17891"
_PROXY_DICT = {"http": _PROXY, "https": _PROXY}


def _download_aafc_csv() -> str:
    """用 curl_cffi 下载 AAFC CSV（绕过 TLS 指纹拦截）。"""
    from curl_cffi import requests as curl_requests

    for attempt in range(3):
        try:
            r = curl_requests.get(
                AAFC_CSV_URL,
                impersonate=_AAFC_IMPERSONATE,
                proxies=_PROXY_DICT,
                timeout=20,
            )
            if r.status_code == 200:
                return r.text
            logger.warning(
                "AAFC CSV: attempt %d returned HTTP %d", attempt + 1, r.status_code,
            )
        except Exception as e:
            logger.warning(
                "AAFC CSV: attempt %d failed: %s", attempt + 1, e,
            )
    raise RuntimeError("AAFC CSV download failed after 3 retries")

# 品类过滤白名单
CATTLE_COMMODITIES = {"Cattle", "Calves"}

# 品类 → 中文标签
CATEGORY_LABELS_CN: dict[str, str] = {
    "Steers": "阉牛",
    "Heifers": "小母牛",
    "Cows": "母牛",
    "Bulls": "公牛",
    "Calves": "犊牛",
}

# CSV 列名映射（法英双语 → snake_case）
_COLUMN_MAP = {
    "EndDt_DtFin": "end_dt",
    "MjrCmdtyEn_PrdtPrncplAn": "commodity_en",
    "MjCmdtyFr_PrdtPrncplFr": "commodity_fr",
    "CtgryEn_CtgrieAn": "category_en",
    "CtgryFr_CtgrieFr": "category_fr",
    "NumHd_NmbTetes": "head_count",
}


async def fetch_slaughter_csv(source_db_path: str, full_refresh: bool = False) -> dict:
    """下载 AAFC Weekly Red Meat Slaughter CSV → 过滤牛类 → 写入周度表 → 月度聚合。

    Args:
        source_db_path: 源 DB 路径（cattle_canada.db）
        full_refresh: 是否全量刷新（忽略增量 checkpoint）

    Returns:
        {"inserted_weekly": int, "inserted_monthly": int, "errors": int}
    """

    conn = sqlite3.connect(source_db_path, timeout=30)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA foreign_keys=ON")

    # v1 → v2 只读迁移（幂等；v1 fetch_state 保留不 DROP）。经 UoW 自提交。
    migrate_fetch_state(source_db_path)

    result = {"inserted_weekly": 0, "inserted_monthly": 0, "errors": 0}

    try:
        # 1. 确定增量起点
        last_end_dt = None if full_refresh else _get_last_end_dt(conn)

        # 2. 下载 CSV
        # 2026-12-04: requests/aiohttp TLS 指纹被 AAFC 网关拒（SSLError），
        # curl_cffi impersonate=chrome124 → 200 CSV 数据 ✅
        csv_text = _download_aafc_csv()

        # 3. 解析 CSV（处理 UTF-8 BOM）
        if csv_text.startswith("\ufeff"):
            csv_text = csv_text[1:]
        reader = csv.DictReader(io.StringIO(csv_text))
        rows = _filter_and_normalize(reader, last_end_dt)
        logger.info("AAFC Slaughter: %d new weekly rows (last_end_dt=%s)", len(rows), last_end_dt)

        if not rows:
            logger.info("AAFC Slaughter: no new data")
            return result

        # 4. 确保表存在
        _ensure_weekly_table(conn)
        _ensure_monthly_table(conn)

        # 5. 写入周度表
        weekly_inserted = _insert_weekly(conn, rows)
        result["inserted_weekly"] = weekly_inserted

        # 6. 月度聚合（DELETE+重建月度表，破坏性写入前备份）
        backup_db(source_db_path, "canada_monthly_reaggregate")
        monthly_inserted = _aggregate_monthly(conn)
        result["inserted_monthly"] = monthly_inserted

        # 7. 更新增量 checkpoint
        max_end_dt = max(r["end_dt"] for r in rows)
        _update_fetch_state(source_db_path, max_end_dt, weekly_inserted)

        conn.commit()
        logger.info(
            "AAFC Slaughter done: weekly=%d monthly=%d",
            weekly_inserted,
            monthly_inserted,
        )

    except Exception as e:
        conn.rollback()
        logger.exception("AAFC Slaughter fetch failed: %s", e)
        result["errors"] += 1
    finally:
        try:
            _last = get_last_date(conn, "canada_federal_slaughter_weekly", "end_dt")
            record_fetch_meta(
                conn,
                "canada_slaughter",
                last_date=_last,
                row_count=result["inserted_weekly"] + result["inserted_monthly"],
            )
        except Exception as _e:
            logger.warning(
                "Swallowed exception (non-fatal, observability added): %s",
                _e,
                exc_info=True,
            )
        conn.close()

    return result


def _get_last_end_dt(conn: sqlite3.Connection) -> str | None:
    """从 fetch_state_v2 表读取上次采集的最大 end_dt（last_data_date 列）。"""
    try:
        row = conn.execute(
            "SELECT last_data_date FROM fetch_state_v2 WHERE source='canada' AND report_id='slaughter'"
        ).fetchone()
        return row[0] if row and row[0] else None
    except sqlite3.OperationalError:
        return None


def _filter_and_normalize(reader: csv.DictReader, last_end_dt: str | None) -> list[dict]:
    """过滤 + 规范化 CSV 行。"""
    rows = []
    for row in reader:
        commodity = row.get("MjrCmdtyEn_PrdtPrncplAn", "").strip()
        if commodity not in CATTLE_COMMODITIES:
            continue

        end_dt = row.get("EndDt_DtFin", "").strip()
        if not end_dt:
            continue

        # 增量过滤
        if last_end_dt and end_dt <= last_end_dt:
            continue

        head_str = row.get("NumHd_NmbTetes", "").strip()
        if not head_str:
            continue

        try:
            head_count = int(head_str)
        except ValueError:
            continue

        rows.append(
            {
                "end_dt": end_dt,
                "commodity_en": commodity,
                "commodity_fr": row.get("MjCmdtyFr_PrdtPrncplFr", "").strip(),
                "category_en": row.get("CtgryEn_CtgrieAn", "").strip(),
                "category_fr": row.get("CtgryFr_CtgrieFr", "").strip(),
                "head_count": head_count,
            }
        )
    return rows


def _ensure_weekly_table(conn: sqlite3.Connection) -> None:
    """确保 canada_federal_slaughter_weekly 表存在。"""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS canada_federal_slaughter_weekly (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            end_dt TEXT NOT NULL,
            commodity_en TEXT NOT NULL,
            commodity_fr TEXT,
            category_en TEXT NOT NULL,
            category_fr TEXT,
            head_count INTEGER NOT NULL,
            UNIQUE(end_dt, commodity_en, category_en)
        )
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_slaughter_weekly_end_dt
        ON canada_federal_slaughter_weekly(end_dt)
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_slaughter_weekly_commodity
        ON canada_federal_slaughter_weekly(commodity_en)
    """)


def _ensure_monthly_table(conn: sqlite3.Connection) -> None:
    """确保 canada_federal_slaughter_monthly 表存在。"""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS canada_federal_slaughter_monthly (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            month TEXT NOT NULL,
            commodity_en TEXT NOT NULL,
            category_en TEXT NOT NULL,
            head_count INTEGER NOT NULL,
            week_count INTEGER DEFAULT 0,
            UNIQUE(month, commodity_en, category_en)
        )
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_slaughter_monthly_month
        ON canada_federal_slaughter_monthly(month)
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_slaughter_monthly_commodity
        ON canada_federal_slaughter_monthly(commodity_en)
    """)


def _insert_weekly(conn: sqlite3.Connection, rows: list[dict]) -> int:
    """批量插入周度数据（INSERT OR IGNORE 去重）。"""
    count = 0
    for r in rows:
        try:
            cur = conn.execute(
                """INSERT OR IGNORE INTO canada_federal_slaughter_weekly
                   (end_dt, commodity_en, commodity_fr, category_en, category_fr, head_count)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    r["end_dt"],
                    r["commodity_en"],
                    r["commodity_fr"],
                    r["category_en"],
                    r["category_fr"],
                    r["head_count"],
                ),
            )
            if cur.rowcount > 0:
                count += 1
        except Exception as _e:
            logger.warning(
                "Swallowed exception (non-fatal, observability added): %s",
                _e,
                exc_info=True,
            )
    return count


def _aggregate_monthly(conn: sqlite3.Connection) -> int:
    """从周度表聚合生成月度数据（幂等 upsert，不再 DELETE 清空月度表，满足 Q3 红线「重拉 ≠ 清表」）。"""
    cur = conn.execute("""
        INSERT INTO canada_federal_slaughter_monthly
            (month, commodity_en, category_en, head_count, week_count)
        SELECT
            strftime('%Y-%m', end_dt) AS month,
            commodity_en,
            category_en,
            SUM(head_count) AS head_count,
            COUNT(DISTINCT end_dt) AS week_count
        FROM canada_federal_slaughter_weekly
        GROUP BY month, commodity_en, category_en
        ON CONFLICT(month, commodity_en, category_en) DO UPDATE SET
            head_count=excluded.head_count,
            week_count=excluded.week_count
    """)
    return cur.rowcount


def _update_fetch_state(source_db_path: str, last_end_dt: str, row_count: int) -> None:
    """更新 fetch_state_v2 增量 checkpoint（Q3 v2：经公共层幂等 upsert，report_id=slaughter）。"""
    write_fetch_state_v2(
        source_db_path,
        "canada",
        report_id="slaughter",
        from_date="",
        to_date="",
        completed=1,
        row_count=row_count,
        last_data_date=last_end_dt,
    )
