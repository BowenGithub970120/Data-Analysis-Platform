"""Bootstrap Missing Data — 一键填充 Cattle Global 所有数据缺口。

用法：
    cd backend/
    python -m src.apps.crawler.cattle_global.infrastructure.db.bootstrap_missing_data

前置条件：
    1. USDA_NASS_API_KEY 环境变量（NASS 数据源需要）
    2. pip install yfinance（谷物期货需要）
    3. 网络连接（所有外部 API）

安全保证：
    - 所有操作均为幂等（可安全重复执行）
    - 不会删除或修改已有数据
    - 失败的表会记录日志并继续处理下一张表
"""

from __future__ import annotations

import asyncio
import logging
import sqlite3
import sys
import time
from pathlib import Path

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 路径设置
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent.parent.parent.parent.parent
_DATA_DIR = _PROJECT_ROOT / "data" / "cattle_global"
sys.path.insert(0, str(_PROJECT_ROOT))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("bootstrap")


def _ensure_db_file(db_path: str) -> None:
    """确保 SQLite 数据库文件存在（空文件即可，adapter 会建表）。"""
    p = Path(db_path)
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.touch()
        logger.info("Created empty DB: %s", db_path)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 1. 确保缺失表 DDL 存在
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_USA_MISSING_TABLES: dict[str, str] = {
    "nass_cold_storage": """
        CREATE TABLE IF NOT EXISTS nass_cold_storage (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            year INTEGER NOT NULL,
            month INTEGER,
            week_ending TEXT,
            commodity TEXT NOT NULL,
            category TEXT,
            state TEXT,
            pounds REAL,
            value REAL,
            UNIQUE(year, month, week_ending, commodity, category, state)
        )
    """,
    "mars_boxed_beef": """
        CREATE TABLE IF NOT EXISTS mars_boxed_beef (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            cutout_type TEXT NOT NULL,
            price REAL,
            load_count INTEGER,
            UNIQUE(date, cutout_type)
        )
    """,
    "mars_feeder_cattle": """
        CREATE TABLE IF NOT EXISTS mars_feeder_cattle (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            weight_class TEXT,
            region TEXT,
            price REAL,
            head_count INTEGER,
            UNIQUE(date, weight_class, region)
        )
    """,
    "mars_weekly_slaughter": """
        CREATE TABLE IF NOT EXISTS mars_weekly_slaughter (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            category TEXT,
            head_count INTEGER,
            avg_weight REAL,
            UNIQUE(date, category)
        )
    """,
    "mars_feedlot_cost": """
        CREATE TABLE IF NOT EXISTS mars_feedlot_cost (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            cost_type TEXT,
            value REAL,
            UNIQUE(date, cost_type)
        )
    """,
}

_CLIMATE_MISSING_TABLES: dict[str, str] = {
    "nino34_bom": """
        CREATE TABLE IF NOT EXISTS nino34_bom (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            year INTEGER NOT NULL,
            month INTEGER NOT NULL,
            value REAL,
            UNIQUE(year, month)
        )
    """,
    "pasture_spei": """
        CREATE TABLE IF NOT EXISTS pasture_spei (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            region TEXT NOT NULL,
            year INTEGER NOT NULL,
            month INTEGER NOT NULL,
            spei REAL,
            pet REAL,
            water_balance REAL,
            UNIQUE(region, year, month)
        )
    """,
    "nass_pasture_condition": """
        CREATE TABLE IF NOT EXISTS nass_pasture_condition (
            state_code TEXT,
            state_name TEXT,
            week_ending TEXT,
            condition_class TEXT,
            condition_pct REAL,
            year INTEGER,
            data_type TEXT,
            inserted_at TEXT DEFAULT (datetime('now')),
            UNIQUE(state_code, week_ending, condition_class)
        )
    """,
}

_GLOBAL_MISSING_TABLES: dict[str, str] = {
    "oecd_meat_consumption": """
        CREATE TABLE IF NOT EXISTS oecd_meat_consumption (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            country_code TEXT NOT NULL,
            country_name TEXT NOT NULL,
            year INTEGER NOT NULL,
            value REAL NOT NULL,
            is_forecast INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """,
}


def ensure_tables_exist() -> None:
    """在目标 DB 中创建所有缺失的表结构。"""
    usa_db = str(_DATA_DIR / "cattle_usa.db")
    climate_db = str(_DATA_DIR / "cattle_climate.db")
    global_db = str(_DATA_DIR / "cattle_global.db")

    _ensure_db_file(global_db)

    for db_path, tables in [
        (usa_db, _USA_MISSING_TABLES),
        (climate_db, _CLIMATE_MISSING_TABLES),
        (global_db, _GLOBAL_MISSING_TABLES),
    ]:
        conn = sqlite3.connect(db_path)
        conn.execute("PRAGMA journal_mode=WAL")
        for tbl_name, ddl in tables.items():
            cur = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
                (tbl_name,),
            )
            if cur.fetchone():
                logger.info("Table already exists: %s (in %s)", tbl_name, Path(db_path).name)
            else:
                conn.execute(ddl)
                conn.commit()
                logger.info("Created table: %s (in %s)", tbl_name, Path(db_path).name)
        conn.close()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 2. 逐表填充数据
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def populate_climate_nino34_bom() -> bool:
    """通过 climate_adapter 拉取 nino34_bom 数据。"""
    import aiohttp

    from backend.src.apps.crawler.cattle_global.infrastructure.adapters.climate_adapter import (
        CLIMATE_INDICES,
        SOURCE,
        _ensure_climate_table,
        _insert_climate_rows,
        _parse_columnar_txt,
    )

    db_path = str(_DATA_DIR / "cattle_climate.db")
    idx_entry = next((i for i in CLIMATE_INDICES if i["key"] == "nino34_bom"), None)
    if idx_entry is None:
        logger.error("nino34_bom: not found in CLIMATE_INDICES")
        return False

    # 先清除可能存在的 stale fetch_state（防止之前标记为 completed 导致跳过）
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT,
            PRIMARY KEY (source, dataset, slice_key)
        )
    """)
    conn.execute(
        "DELETE FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
        (SOURCE, "nino34_bom", "latest"),
    )
    conn.commit()

    timeout = aiohttp.ClientTimeout(total=60)
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

    try:
        async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
            url = idx_entry["url"]
            async with session.get(url) as resp:
                if resp.status != 200:
                    logger.error("nino34_bom: HTTP %d", resp.status)
                    return False
                text = await resp.text()

            rows = _parse_columnar_txt(text, "nino34_bom", "value")

            if not rows:
                logger.warning("nino34_bom: no data parsed")
                return False

            _ensure_climate_table(conn, "nino34_bom", rows[0])
            count = _insert_climate_rows(conn, "nino34_bom", rows)
            conn.execute(
                "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,?,datetime('now'))",
                (SOURCE, "nino34_bom", "latest", count),
            )
            conn.commit()
            logger.info("nino34_bom: done, %d rows", count)
            return True
    except Exception as exc:
        logger.error("nino34_bom: %s", exc)
        return False
    finally:
        conn.close()


async def populate_climate_tables() -> None:
    """填充 cattle_climate.db 中缺失/为空的表。"""
    db_path = str(_DATA_DIR / "cattle_climate.db")

    # 检查哪些表需要填充
    conn = sqlite3.connect(db_path)
    needs_population: list[str] = []
    for tbl in [
        "nino34_bom",
        "pasture_spei",
        "pasture_drought_index",
        "nass_crop_progress",
        "nass_pasture_condition",
        "us_pdsi_state",
    ]:
        cur = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (tbl,))
        if cur.fetchone():
            cnt = conn.execute(f'SELECT COUNT(*) FROM "{tbl}"').fetchone()[0]
            if cnt == 0:
                needs_population.append(tbl)
                logger.info("Climate table '%s': 0 rows, needs population", tbl)
        else:
            needs_population.append(tbl)
            logger.info("Climate table '%s': MISSING, needs creation", tbl)
    conn.close()

    for tbl in needs_population:
        logger.info("--- Populating climate table: %s ---", tbl)

        if tbl == "nino34_bom":
            ok = await populate_climate_nino34_bom()
            if not ok:
                logger.warning("%s: population failed, will retry next run", tbl)

        elif tbl == "pasture_spei":
            # SPEI depends on pasture_weather_monthly being populated first
            try:
                from backend.src.apps.crawler.cattle_global.infrastructure.adapters.pasture_spei_adapter import (
                    fetch_pasture_spei,
                )

                result = await fetch_pasture_spei(db_path)
                logger.info(
                    "pasture_spei: inserted=%d, skipped=%d, errors=%d",
                    result.get("inserted", 0),
                    result.get("skipped", 0),
                    result.get("errors", 0),
                )
            except Exception as exc:
                logger.error("pasture_spei: %s", exc)

        elif tbl == "pasture_drought_index":
            # pasture_drought_index is computed by pasture_weather_adapter
            try:
                from backend.src.apps.crawler.cattle_global.infrastructure.adapters.pasture_weather_adapter import (
                    fetch_pasture_weather,
                )

                result = await fetch_pasture_weather(db_path)
                logger.info(
                    "pasture_weather (incl. drought_index): inserted=%d, skipped=%d, errors=%d",
                    result.get("inserted", 0),
                    result.get("skipped", 0),
                    result.get("errors", 0),
                )
            except Exception as exc:
                logger.error("pasture_weather/drought_index: %s", exc)

        elif tbl == "nass_crop_progress":
            # Populated by NASS Crop collector
            try:
                from backend.db.engine import SessionLocal
                from backend.src.apps.crawler.cattle_global.infrastructure.collectors.nass_pasture_crop_collector import (
                    NASSPastureCropCollector,
                )

                session = SessionLocal()
                try:
                    collector = NASSPastureCropCollector(session)
                    result = await collector.collect(full_refresh=True)
                    logger.info(
                        "nass_pasture_crop: inserted=%d, skipped=%d, errors=%d, success=%s",
                        result.rows_inserted,
                        result.rows_skipped,
                        result.rows_errors,
                        result.success,
                    )
                finally:
                    session.close()
            except Exception as exc:
                logger.error("nass_pasture_crop: %s", exc)

        elif tbl == "nass_pasture_condition":
            # Populated by NASS Pasture Condition collector
            try:
                from backend.db.engine import SessionLocal
                from backend.src.apps.crawler.cattle_global.infrastructure.collectors.nass_pasture_condition_collector import (
                    NASSPastureConditionCollector,
                )

                session = SessionLocal()
                try:
                    collector = NASSPastureConditionCollector(session)
                    result = await collector.collect(full_refresh=True)
                    logger.info(
                        "nass_pasture_condition: inserted=%d, skipped=%d, errors=%d, success=%s",
                        result.rows_inserted,
                        result.rows_skipped,
                        result.rows_errors,
                        result.success,
                    )
                finally:
                    session.close()
            except Exception as exc:
                logger.error("nass_pasture_condition: %s", exc)

        elif tbl == "us_pdsi_state":
            try:
                from backend.src.apps.crawler.cattle_global.infrastructure.adapters.pasture_pdsi_adapter import (
                    fetch_pasture_pdsi,
                )

                result = await fetch_pasture_pdsi(db_path)
                logger.info(
                    "us_pdsi_state: inserted=%d, skipped=%d, errors=%d",
                    result.get("inserted", 0),
                    result.get("skipped", 0),
                    result.get("errors", 0),
                )
            except Exception as exc:
                logger.error("us_pdsi_state: %s", exc)


async def populate_usa_tables() -> None:
    """填充 cattle_usa.db 中缺失的表（mars_* + nass_cold_storage）。"""
    db_path = str(_DATA_DIR / "cattle_usa.db")

    tables_to_populate = [
        "mars_boxed_beef",
        "mars_feeder_cattle",
        "mars_weekly_slaughter",
        "mars_feedlot_cost",
        "nass_cold_storage",
    ]

    conn = sqlite3.connect(db_path)
    needs_population: list[str] = []
    for tbl in tables_to_populate:
        cur = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (tbl,))
        if cur.fetchone():
            cnt = conn.execute(f'SELECT COUNT(*) FROM "{tbl}"').fetchone()[0]
            if cnt == 0:
                needs_population.append(tbl)
        else:
            needs_population.append(tbl)
    conn.close()

    for tbl in needs_population:
        logger.info("--- Populating USA table: %s ---", tbl)

        if tbl.startswith("mars_"):
            try:
                from backend.src.apps.crawler.cattle_global.infrastructure.adapters.mars_adapter import (
                    fetch_mars,
                )

                result = await fetch_mars(db_path)
                logger.info(
                    "mars (all tables): inserted=%d, skipped=%d, errors=%d",
                    result.get("inserted", 0),
                    result.get("skipped", 0),
                    result.get("errors", 0),
                )
                break  # fetch_mars populates all 4 tables at once
            except Exception as exc:
                logger.error("mars: %s", exc)
                break

        elif tbl == "nass_cold_storage":
            try:
                from backend.src.apps.crawler.cattle_global.infrastructure.adapters.nass_cold_storage_adapter import (
                    fetch_cold_storage,
                )

                result = await fetch_cold_storage(db_path)
                logger.info(
                    "nass_cold_storage: inserted=%d, skipped=%d, errors=%d",
                    result.get("inserted", 0),
                    result.get("skipped", 0),
                    result.get("errors", 0),
                )
            except Exception as exc:
                logger.error("nass_cold_storage: %s", exc)


async def populate_oecd_table() -> None:
    """填充 cattle_global.db 中的 OECD 数据。"""
    db_path = str(_DATA_DIR / "cattle_global.db")
    _ensure_db_file(db_path)

    try:
        from backend.src.apps.crawler.cattle_global.infrastructure.collectors.oecd_collector import (
            _fetch_oecd_meat_consumption,
        )

        count = await _fetch_oecd_meat_consumption(db_path)
        logger.info("oecd_meat_consumption: %d rows written", count)
    except Exception as exc:
        logger.error("oecd_meat_consumption: %s", exc)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 3. 汇总报告
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def print_summary() -> None:
    """打印所有数据库表的最终行数。"""
    print("\n" + "=" * 60)
    print("  BOOTSTRAP SUMMARY — Final Row Counts")
    print("=" * 60)

    for label, db_path in [
        ("cattle_usa.db", _DATA_DIR / "cattle_usa.db"),
        ("cattle_climate.db", _DATA_DIR / "cattle_climate.db"),
        ("cattle_global.db", _DATA_DIR / "cattle_global.db"),
    ]:
        if not db_path.exists():
            print(f"\n  {label}: FILE NOT FOUND")
            continue

        conn = sqlite3.connect(str(db_path))
        tables = [
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' "
                "AND name != 'fetch_state' ORDER BY name"
            ).fetchall()
        ]
        print(f"\n  [{label}]  ({len(tables)} data tables)")
        for t in tables:
            cnt = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
            flag = " ⚠ EMPTY" if cnt == 0 else ""
            print(f"    {t:<35s} {cnt:>10,d} rows{flag}")
        conn.close()

    print("\n" + "=" * 60)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 入口
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def main() -> None:
    """执行全部 4 个步骤。"""
    t0 = time.time()

    # Step 1: 确保表结构存在
    logger.info("=" * 50)
    logger.info("Step 1/4: Ensuring table DDL exists...")
    ensure_tables_exist()

    # Step 2: 填充 USA 缺失表
    logger.info("=" * 50)
    logger.info("Step 2/4: Populating USA missing tables...")
    await populate_usa_tables()

    # Step 3: 填充 Climate 缺失表
    logger.info("=" * 50)
    logger.info("Step 3/4: Populating Climate missing tables...")
    await populate_climate_tables()

    # Step 4: 填充 OECD 数据
    logger.info("=" * 50)
    logger.info("Step 4/4: Populating OECD data...")
    await populate_oecd_table()

    elapsed = time.time() - t0
    logger.info("=" * 50)
    logger.info("Bootstrap complete in %.1f seconds.", elapsed)

    print_summary()


if __name__ == "__main__":
    asyncio.run(main())
