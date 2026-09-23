"""加拿大 StatCan CSV 数据下载适配器。

数据来源：Statistics Canada (StatCan)。
下载方式：ZIP 内嵌 CSV 下载 → 解析 → 写入源 DB。
StatCan 目前支持直连访问，也兼容通过 STATCAN_PROXY 环境变量配置代理。

迁移自 cattle_global/src/canada/download_csv.py + download_extra.py + fetch_wds.py。
"""

from __future__ import annotations

import csv
import io
import logging
import sqlite3
import zipfile

import aiohttp

from backend.src.shared.core.ssrf import guarded_session
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import (
    request_fallback,
)
from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import get_statcan_proxy
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
)

logger = logging.getLogger(__name__)

SOURCE = "canada"
BASE_URL = "https://www150.statcan.gc.ca/n1/tbl/csv"

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 表定义 (PID → {name, desc, date_col})
# 原始转录 18 个 PID（14 主表 + 4 补充）；经维度错配扫描已剔除 10 个错误映射
# （32100021 盆栽植物 / 32100019 牛犊 / 32100150 生猪 / 32100160 生猪 /
#  32100203 生猪胴体 / 32100143 羊 / 32100041 家庭收入 / 32100042 玉米大豆 /
#  32100127 油菜压榨 / 32100256 谷物供给），现余 8 个有效 PID。
# ⚠️ 新增 PID 前必须做维度校验：确认落库表含 cattle/beef/dairy/calf 类主体值，
#    否则会重蹈错配覆辙（见下方逐条剔除注释）。
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

TABLES: dict[int, dict] = {
    # 主表 (download_csv.py)
    32100125: {"name": "cattle_farm_meat_prod", "desc": "牛农产量+肉产量"},
    32100130: {"name": "cattle_inventory", "desc": "存栏量（分类×农场类型）"},
    32100139: {"name": "cattle_supply_disp", "desc": "牛供需统计"},
    32100124: {"name": "livestock_value_head", "desc": "牲畜头均价值"},
    32100077: {"name": "farm_prices", "desc": "农产品价格"},
    32100137: {"name": "frozen_meat_stocks", "desc": "冻冷藏肉库存"},
    # 注：32100019 已剔除——StatCan PID 32100019 落库 cattle_calves_inventory 后，
    # 全表零牛类值（无任何 cattle/calf/beef 维度），属迁移转录错配，数据不可用。
    # 注：32100020 已剔除（2026-09-03）——StatCan PID 32100020 官方表名为
    # "Farm operators classified by farm type and country of birth,
    #  Agriculture–Population Linkage, 2016, inactive"：ARCHIVED、单年 2016、
    #  UOM=Farm operators（人数，非头数/吨），落库 cattle_supply_balance 后与牛供需无关，
    #  属迁移转录错配；牛供需语义由 32100139 cattle_supply_disp 完整覆盖。
    #  该表已于 2026-09-03 从 DB DROP（备份 cattle_canada.db.bak_20260903_drop_supply_balance）。
    # 注：32100021 已被剔除——StatCan PID 32100021 实为盆栽植物(potted plants)统计
    # cube，错误配成 cattle_slaughter_pid（Variety 列全为 potted azaleas/lilies 等）。
    # 加拿大牛屠宰以 AAFC canada_federal_slaughter_monthly 为准。
    # 注：32100041 已剔除——StatCan PID 32100041 实为家庭收入(household income by source)统计 cube，
    # 落库 cattle_live_exports 后维度为 Major_source_of_household_income / Household_income / UOM=Households，
    # 与"活牛出口"完全无关，迁移转录错配。
    # 注：32100042 已剔除——StatCan PID 32100042 实为玉米/大豆种植面积产量(corn/soybean) cube，
    # 落库 cattle_live_imports 后维度为 Harvest_disposition / Type_of_crop=Total corn for grain，与"活牛进口"无关。
    # 注：32100150 已剔除——StatCan PID 32100150 实为生猪(hogs/pigs)统计 cube，
    # 落库 dairy_farm_count 后 Livestock 维度全为 All hogs and pigs / Sows farrowed / Pig crop，
    # 与"奶牛场"语义不符，迁移转录错配。
    # 注：32100160 已剔除——StatCan PID 32100160 同为生猪统计 cube，
    # 落库 dairy_stats 后 Livestock 维度全为 Hogs, total / Boars / Sows and gilts，与"奶业"不符。
    # 注：32100203 已剔除——StatCan PID 32100203 实为生猪胴体分级 cube，
    # 落库 beef_carcass_grades 后 Livestock 维度全为 All hogs and pigs / Market hogs，
    # 与"牛肉胴体分级"不符。
    # 补充表 (download_extra.py)
    # 注：32100127 已剔除——StatCan PID 32100127 实为油菜/大豆压榨制油(canola/soybean crushing) cube，
    # 落库 monthly_slaughter 后维度为 Process=Seed crushed / Commodity=Canola,Soybean / UOM=Tonnes，
    # 与"月度屠宰量"无关，迁移转录错配（加拿大屠宰以 AAFC canada_federal_slaughter_monthly 为准）。
    32100138: {"name": "cattle_beef_trade", "desc": "活牛+牛肉国际贸易"},
    # 注：32100143 已剔除——StatCan PID 32100143 实为羊(sheep/lambs)统计 cube，
    # 落库 beef_supply_balance 后 Livestock 维度全为 All sheep and lambs / Ewes / Lamb crop，
    # 与"牛肉供需平衡"不符，迁移转录错配。
    # 注：32100256 已剔除——StatCan PID 32100256 实为谷物供给(grain supply) cube，
    # 落库 red_meat_supply 后维度为 Type_of_crop=Wheat/Oats/Barley/Canola / UOM=Bushels，与"红肉供给"无关。
}

# 内部列（不需要写入 DB）
SKIP_COLS = {"VECTOR", "COORDINATE", "TERMINATED", "DECIMALS", "SYMBOL", "STATUS", "DGUID"}


def _normalize_key(k: str) -> str:
    """清理 StatCan CSV 列名。"""
    return k.strip().replace("/", "_").replace(" ", "_").replace("(", "").replace(")", "")


def _normalize_row(row: dict) -> dict:
    """清理行数据：清理列名 + 去除空白值。"""
    clean: dict = {}
    for k, v in row.items():
        kn = _normalize_key(k)
        clean[kn] = v.strip() if v else None
    return clean


def _natural_key_cols(sample_row: dict) -> list[str]:
    """自然键列：除度量列 `value` 与技术列 `row_hash` 外的全部列。

    StatCan cube 的一行由 REF_DATE + GEO + 各维度列 + UOM/SCALAR 唯一确定。
    """
    return [k for k in sample_row.keys() if k not in {"value", "row_hash"}]


def _ensure_table(conn: sqlite3.Connection, table_name: str, sample_row: dict) -> None:
    """确保表存在（基于样本行推断列类型）并保证自然键唯一索引存在。

    历史缺陷：本函数原先只建表、不建唯一约束，`_insert_row` 的 `INSERT OR IGNORE`
    因此完全失效——每次 full_refresh 都会整表追加一份（farm_prices 曾
    354207 = 118069×3，cattle_inventory 曾 154662 = 51554×3）。
    """
    cursor = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (table_name,),
    )
    if not cursor.fetchone():
        cols = []
        for key, val in sample_row.items():
            col_type = "REAL" if isinstance(val, (int, float)) else "TEXT"
            cols.append(f'"{key}" {col_type}')
        # 确保 row_hash 列
        cols.append('"row_hash" TEXT')

        create_sql = f'CREATE TABLE IF NOT EXISTS "{table_name}" ({", ".join(cols)})'
        conn.execute(create_sql)
        logger.info("Created table: %s (%d columns)", table_name, len(cols))

    # 自然键唯一索引：让写入真正幂等（对已存在的历史表同样补建）
    key_cols = _natural_key_cols(sample_row)
    if key_cols:
        quoted_key = ", ".join(f'"{c}"' for c in key_cols)
        conn.execute(f'CREATE UNIQUE INDEX IF NOT EXISTS "ux_{table_name}" ON "{table_name}" ({quoted_key})')
    conn.commit()


async def fetch_canada(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 StatCan 下载 CSV ZIP 数据并写入源 DB。

    通过 VPN 代理访问 StatCan，逐表下载 ZIP → 解析 CSV → 写入 SQLite。
    增量模式：检查 fetch_state 表，已完成表跳过。

    Args:
        source_db_path: 源 DB 路径（cattle_canada.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    proxy_url = get_statcan_proxy()  # 可选：STATCAN_PROXY 环境变量，未配置时直连
    if proxy_url:
        logger.info("StatCan using proxy: %s", proxy_url)
    else:
        logger.info("StatCan connecting directly (no proxy configured)")

    total_inserted = 0
    total_skipped = 0
    total_errors = 0

    conn = sqlite3.connect(source_db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA foreign_keys=ON")

    # 确保 fetch_state 元数据表
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT, last_data_date TEXT DEFAULT '',
            PRIMARY KEY (source, dataset, slice_key)
        )
    """)
    # 幂等迁移：旧库 fetch_state 可能为 6 列（缺 last_data_date），补列对齐 7 列形态。
    try:
        cols = [r[1] for r in conn.execute("PRAGMA table_info(fetch_state)").fetchall()]
        if "last_data_date" not in cols:
            conn.execute("ALTER TABLE fetch_state ADD COLUMN last_data_date TEXT DEFAULT ''")
            conn.commit()
            logger.info("StatCan: migrated fetch_state to add last_data_date column")
    except Exception:
        pass

    connector = aiohttp.TCPConnector(limit=3)
    timeout = aiohttp.ClientTimeout(total=120)

    try:
        async with guarded_session(
            connector=connector,
            timeout=timeout,
            headers={"User-Agent": "Mozilla/5.0"},
        ) as session:
            for pid, info in TABLES.items():
                tname = info["name"]

                # 检查增量完成标记（full_refresh 时跳过）
                if not full_refresh:
                    cur = conn.execute(
                        "SELECT completed FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
                        (SOURCE, str(pid), "full"),
                    )
                    row = cur.fetchone()
                    if row and row[0]:
                        logger.debug("StatCan %s (%s): already fetched, skipping", tname, info["desc"])
                        continue

                logger.info("StatCan %s (%s): fetching PID=%d", tname, info["desc"], pid)
                url = f"{BASE_URL}/{pid}-eng.zip"

                try:
                    async with request_fallback(session, "GET", url, proxy_url=proxy_url) as resp:
                        if resp.status != 200:
                            logger.warning("StatCan PID %d: HTTP %d", pid, resp.status)
                            total_errors += 1
                            continue

                        zip_bytes = await resp.read()

                    # 解析 ZIP
                    zf = zipfile.ZipFile(io.BytesIO(zip_bytes))
                    csv_files = [f for f in zf.namelist() if f.endswith(".csv")]
                    if not csv_files:
                        logger.warning("StatCan PID %d: no CSV in ZIP, skip (will retry next run)", pid)
                        continue

                    content = zf.read(csv_files[0]).decode("utf-8-sig")
                    reader = csv.DictReader(io.StringIO(content))

                    # 读取第一行建立表结构
                    first = next(reader, None)
                    if not first:
                        logger.warning("StatCan PID %d: empty CSV", pid)
                        continue

                    clean_first = _normalize_row(first)
                    # 提取 VALUE 为数值列
                    try:
                        value = float(clean_first.pop("VALUE", 0) or 0)
                    except (ValueError, TypeError):
                        value = 0.0
                    for sk in SKIP_COLS:
                        clean_first.pop(sk, None)
                    clean_first["value"] = value

                    _ensure_table(conn, tname, clean_first)

                    # 写入第一行
                    _insert_row(conn, tname, clean_first)
                    count = 1

                    # 批量写入剩余行
                    batch: list[dict] = []
                    for row in reader:
                        clean = _normalize_row(row)
                        try:
                            v = float(clean.pop("VALUE", 0) or 0)
                        except (ValueError, TypeError):
                            v = 0.0
                        for sk in SKIP_COLS:
                            clean.pop(sk, None)
                        clean["value"] = v
                        batch.append(clean)
                        count += 1

                        if len(batch) >= 1000:
                            for r in batch:
                                _insert_row(conn, tname, r)
                            batch.clear()

                    if batch:
                        for r in batch:
                            _insert_row(conn, tname, r)

                    # 标记完成
                    conn.execute(
                        "INSERT OR REPLACE INTO fetch_state(source,dataset,slice_key,completed,row_count,updated_at) VALUES(?,?,?,1,?,datetime('now'))",
                        (SOURCE, str(pid), "full", count),
                    )
                    conn.commit()
                    total_inserted += count
                    logger.info("StatCan %s: done, %d rows", tname, count)

                except Exception as exc:
                    logger.error("StatCan PID %d (%s): %s", pid, tname, exc)
                    total_errors += 1

    finally:
        try:
            _last = get_last_date(conn, "cattle_farm_meat_prod", "REF_DATE")
            record_fetch_meta(conn, "canada", last_date=_last, row_count=total_inserted)
        except Exception as _e:
            logger.warning(
                "Swallowed exception (non-fatal, observability added): %s",
                _e,
                exc_info=True,
            )
        conn.close()

    logger.info(
        "StatCan CSV fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted,
        total_skipped,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


def _insert_row(conn: sqlite3.Connection, table: str, row: dict) -> None:
    """插入单行（幂等 upsert）。

    依赖 `_ensure_table` 建立的自然键唯一索引：
    - 新行 → INSERT；
    - full_refresh 重跑的重复行 → 命中冲突，用新值覆盖（结果幂等，不再整表追加）；
    - 上游修订数值 → `value` 不在自然键内，取新值，不留旧副本。
    """
    cols = list(row.keys())
    quoted = ", ".join(f'"{c}"' for c in cols)
    placeholders = ", ".join("?" for _ in cols)
    values = tuple(row[c] for c in cols)
    value_col = "value" if "value" in row else ("VALUE" if "VALUE" in row else None)
    if value_col:
        sql = (
            f'INSERT INTO "{table}" ({quoted}) VALUES ({placeholders}) '
            f'ON CONFLICT DO UPDATE SET "{value_col}"=excluded."{value_col}"'
        )
    else:
        sql = f'INSERT OR IGNORE INTO "{table}" ({quoted}) VALUES ({placeholders})'
    conn.execute(sql, values)
