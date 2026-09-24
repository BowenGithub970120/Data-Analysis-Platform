"""Eurostat Comext 牛肉贸易数据适配器。

数据来源：Eurostat API。
- 主数据源: DS-045409 (HS6 级别牛肉贸易) — 2025 年起已废弃 (HTTP 404)
- 降级数据源: ext_lt_intratrd (SITC 产品组级别食品贸易)

表结构: comext_beef_trade
- product: 产品代码 (HS6 或 SITC)
- flow: "1"=进口, "2"=出口
- time: 时间 (年度)
- value: 贸易额 (百万欧元)
- unit: "VALUE_IN_EUROS"
- reporter: 报告国 (EU 成员国)
- partner: 贸易伙伴 (EU27/Extra-EU/World)
"""

from __future__ import annotations

import asyncio
import logging
import sqlite3
from datetime import datetime
from typing import Any

import aiohttp

from backend.src.shared.core.ssrf import guarded_session
from backend.src.apps.crawler.cattle_global.infrastructure.shared.backup_guard import backup_db
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
)

logger = logging.getLogger(__name__)

SOURCE = "europe_comext"
API_BASE = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data"

# 原始 HS6 数据集 (已废弃)
DATASET_HS6 = "DS-045409"

# 降级数据集: SITC 产品组级别贸易
DATASET_FALLBACK = "ext_lt_intratrd"

# 牛肉相关 HS6 代码 (原始数据集使用)
CATTLE_HS6 = {
    "010210",
    "010221",
    "010229",
    "010231",
    "010239",
    "010290",
    "020110",
    "020120",
    "020130",
    "020210",
    "020220",
    "020230",
    "020610",
    "020621",
    "020622",
    "020629",
    "150210",
    "150290",
    "160250",
}

# 降级模式下的 SITC 食品类标签（_get_dim_label 返回 label 而非 code）
SITC_FOOD_LABEL = "Food, drinks and tobacco"

# 降级模式下关注的 indic_et 指标标签
INDIC_IMPORT_LABEL = "Imports in million of ECU/EURO"  # 进口额 (百万欧元)
INDIC_EXPORT_LABEL = "Exports in million of ECU/EURO"  # 出口额 (百万欧元)

# comext_beef_trade 表统一列结构
_TABLE_COLUMNS = ["product", "flow", "time", "value", "unit", "reporter", "partner"]


def _parse_dims(payload: dict) -> tuple[list[str], dict[str, dict[str, str]], dict[str, int]]:
    """解析 Eurostat flat-index 维度结构。

    Returns:
        (order, cats, sizes) — 维度顺序、每维度索引→标签映射、每维度大小
    """
    dims = payload.get("dimension", {})
    order = list(dims.keys())
    cats: dict[str, dict[str, str]] = {}
    sizes: dict[str, int] = {}
    for dim_id in order:
        dm = dims[dim_id]
        cat = dm.get("category", {})
        idx_map = cat.get("index", {})
        lbl_map = cat.get("label", {})
        cats[dim_id] = {str(v): lbl_map.get(k, k) for k, v in idx_map.items()}
        sizes[dim_id] = len(idx_map)
    return order, cats, sizes


def _decode_flat(flat_idx: int, order: list[str], sizes: dict[str, int]) -> dict[str, int]:
    """将 flat index 解码为各维度索引。"""
    result: dict[str, int] = {}
    divisor = 1
    for dim_id in reversed(order):
        sz = sizes[dim_id]
        result[dim_id] = (flat_idx // divisor) % sz
        divisor *= sz
    return result


def _sfloat(val: Any) -> float | None:
    """安全浮点数转换。"""
    try:
        import math

        v = float(val)
        return None if math.isnan(v) else v
    except (ValueError, TypeError):
        return None


async def fetch_eurostat_comext(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 Eurostat 拉取牛肉/食品贸易数据并写入源 DB。

    优先尝试 HS6 级别数据集 (DS-045409)，若不可用则降级至
    SITC 产品组级别数据集 (ext_lt_intratrd) 的食品类贸易数据。

    Args:
        source_db_path: 源 DB 路径（cattle_europe.db）
        full_refresh: 是否全量刷新

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    conn = sqlite3.connect(source_db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA foreign_keys=ON")

    # 确保元数据表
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
            logger.info("Eurostat Comext: migrated fetch_state to add last_data_date column")
    except Exception:
        pass

    slice_key = "all"

    # 检查增量
    if not full_refresh:
        cur = conn.execute(
            "SELECT completed FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
            (SOURCE, DATASET_HS6, slice_key),
        )
        row = cur.fetchone()
        if row and row[0]:
            logger.info("Eurostat Comext: already fetched, skipping")
            conn.close()
            return {"inserted": 0, "skipped": 0, "errors": 0}
    else:
        conn.execute(
            "DELETE FROM fetch_state WHERE source=? AND dataset=?",
            (SOURCE, DATASET_HS6),
        )
        conn.commit()

    # 确保数据表存在
    _ensure_comext_table(conn, source_db_path)

    # 部分数据集响应体大（ext_lt_intratrd ~61K cells），Eurostat 计算 + 跨国传输
    # 可能超过默认 600s。提升至 900s 提高成功率。
    timeout = aiohttp.ClientTimeout(total=900)

    try:
        async with guarded_session(timeout=timeout) as session:
            count = 0

            # ── 尝试 1: HS6 级别数据集 (DS-045409) ──
            try:
                logger.info("Eurostat Comext: trying %s (HS6)...", DATASET_HS6)
                async with session.get(f"{API_BASE}/{DATASET_HS6}?format=JSON&lang=en&lastTimePeriod=24") as resp:
                    if resp.status == 200:
                        payload = await resp.json()
                        count = _parse_and_insert_hs6(conn, payload)
                        logger.info("Eurostat Comext HS6: %d rows", count)
                    else:
                        logger.warning(
                            "Eurostat Comext: %s returned HTTP %d, falling back to %s",
                            DATASET_HS6,
                            resp.status,
                            DATASET_FALLBACK,
                        )
            except asyncio.TimeoutError:
                logger.warning(
                    "Eurostat Comext HS6 (%s) timed out, falling back to %s",
                    DATASET_HS6,
                    DATASET_FALLBACK,
                )
            except Exception as exc:
                logger.warning("Eurostat Comext HS6 failed: %s, falling back", exc)

            # ── 尝试 2: SITC 降级数据集 (ext_lt_intratrd) ──
            if count == 0:
                logger.info("Eurostat Comext: using fallback %s...", DATASET_FALLBACK)
                try:
                    async with session.get(
                        f"{API_BASE}/{DATASET_FALLBACK}?format=JSON&lang=en&lastTimePeriod=12"
                    ) as resp:
                        if resp.status == 200:
                            payload = await resp.json()
                            count = _parse_and_insert_fallback(conn, payload)
                            logger.info("Eurostat Comext fallback: %d rows", count)
                        else:
                            logger.error("Eurostat Comext fallback: HTTP %d", resp.status)
                except asyncio.TimeoutError:
                    logger.error(
                        "Eurostat Comext fallback (%s) timed out — dataset too large",
                        DATASET_FALLBACK,
                    )
                except Exception as exc:
                    logger.error("Eurostat Comext fallback failed: %s", exc)

            # 仅当实际写入数据时才标记 completed=1
            if count > 0:
                conn.execute(
                    "INSERT OR REPLACE INTO fetch_state(source,dataset,slice_key,completed,row_count,updated_at) "
                    "VALUES(?,?,?,1,?,datetime('now'))",
                    (SOURCE, DATASET_HS6, slice_key, count),
                )
            else:
                logger.warning("Eurostat Comext: 0 rows fetched, NOT marking as completed")
            conn.commit()

            try:
                _last = get_last_date(conn, "comext_beef_trade", "time")
                record_fetch_meta(conn, "eurostat_comext", last_date=_last, row_count=count)
            except Exception as _e:
                logger.warning(
                    "Swallowed exception (non-fatal, observability added): %s",
                    _e,
                    exc_info=True,
                )

            return {"inserted": count, "skipped": 0, "errors": 0 if count > 0 else 1}

    except asyncio.TimeoutError:
        logger.error("Eurostat Comext: timed out after all attempts")
        return {"inserted": 0, "skipped": 0, "errors": 1}
    except Exception as exc:
        logger.error("Eurostat Comext: %s", exc)
        return {"inserted": 0, "skipped": 0, "errors": 1}

    finally:
        conn.close()


def _ensure_comext_table(conn: sqlite3.Connection, source_db_path: str | None = None) -> None:
    """确保 comext_beef_trade 表存在（统一列结构）。schema 不匹配删除重建前先备份。"""
    cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='comext_beef_trade'")
    if cursor.fetchone():
        # 检查列结构是否正确
        cur = conn.execute("PRAGMA table_info(comext_beef_trade)")
        existing_cols = {row[1] for row in cur.fetchall()}
        expected = set(_TABLE_COLUMNS)
        if expected.issubset(existing_cols):
            return
        # 列不匹配，删除重建
        logger.warning("comext_beef_trade schema mismatch, dropping and recreating")
        if source_db_path:
            backup_db(source_db_path, "comext_schema_drop")
        conn.execute("DROP TABLE IF EXISTS comext_beef_trade")

    col_defs = [f'"{c}" TEXT' for c in _TABLE_COLUMNS[:-1]] + [f'"{_TABLE_COLUMNS[-1]}" REAL']
    create_sql = f"CREATE TABLE IF NOT EXISTS comext_beef_trade ({', '.join(col_defs)})"
    conn.execute(create_sql)
    conn.commit()


def _parse_and_insert_hs6(conn: sqlite3.Connection, payload: dict) -> int:
    """解析 HS6 级别 Comext 数据并插入。

    DS-045409 维度: freq, reporter, partner, product, flow, unit, time
    """
    order, cats, sizes = _parse_dims(payload)
    values = payload.get("value", {})
    logger.info("Eurostat Comext HS6 dims: %s, sizes: %s, values: %d", order, sizes, len(values))

    count = 0
    batch: list[tuple] = []

    for idx_str, val in values.items():
        flat_idx = int(idx_str)
        idx_dict = _decode_flat(flat_idx, order, sizes)

        # 构建行数据
        row_data: dict[str, Any] = {}
        for dim_id in order:
            col = dim_id.lower().replace("-", "_")[:30]
            cat_idx = str(idx_dict.get(dim_id, 0))
            label = cats.get(dim_id, {}).get(cat_idx, cat_idx)
            row_data[col] = label

        row_data["value"] = _sfloat(val)

        # 映射到统一列结构
        product = row_data.get("product", "")
        flow = row_data.get("flow", "")
        time_val = row_data.get("time", "")
        value = row_data.get("value")
        unit = row_data.get("unit", "")
        reporter = row_data.get("reporter", "")
        partner = row_data.get("partner", "")

        batch.append((product, flow, time_val, value, unit, reporter, partner))
        count += 1

        if len(batch) >= 5000:
            _batch_insert(conn, "comext_beef_trade", _TABLE_COLUMNS, batch)
            batch.clear()
            logger.debug("Eurostat Comext HS6: %d rows...", count)

    if batch:
        _batch_insert(conn, "comext_beef_trade", _TABLE_COLUMNS, batch)

    return count


def _parse_and_insert_fallback(conn: sqlite3.Connection, payload: dict) -> int:
    """解析 SITC 降级数据 (ext_lt_intratrd) 并插入。

    维度: freq, indic_et, sitc06, partner, geo, time
    仅提取 SITC0_1 (Food, drinks and tobacco) 的进口/出口额。
    """
    order, cats, sizes = _parse_dims(payload)
    values = payload.get("value", {})
    logger.info("Eurostat Comext fallback dims: %s, values: %d", order, len(values))

    # 构建 indic_et → flow 映射
    count = 0
    batch: list[tuple] = []

    for idx_str, val in values.items():
        flat_idx = int(idx_str)
        idx_dict = _decode_flat(flat_idx, order, sizes)

        # 提取各维度
        indic = _get_dim_label(idx_dict, cats, "indic_et", order)
        sitc = _get_dim_label(idx_dict, cats, "sitc06", order)
        partner = _get_dim_label(idx_dict, cats, "partner", order)
        geo = _get_dim_label(idx_dict, cats, "geo", order)
        time_val = _get_dim_label(idx_dict, cats, "time", order)

        # 仅关注食品类 (SITC0_1: Food, drinks and tobacco)
        if sitc != SITC_FOOD_LABEL:
            continue

        # 映射 indic_et → flow
        if indic == INDIC_IMPORT_LABEL:
            flow = "1"  # 进口
        elif indic == INDIC_EXPORT_LABEL:
            flow = "2"  # 出口
        else:
            continue  # 跳过其他指标 (贸易余额、份额等)

        value = _sfloat(val)

        batch.append((sitc, flow, time_val, value, "VALUE_IN_EUROS", geo, partner))
        count += 1

        if len(batch) >= 5000:
            _batch_insert(conn, "comext_beef_trade", _TABLE_COLUMNS, batch)
            batch.clear()
            logger.debug("Eurostat Comext fallback: %d rows...", count)

    if batch:
        _batch_insert(conn, "comext_beef_trade", _TABLE_COLUMNS, batch)

    return count


def _get_dim_label(
    idx_dict: dict[str, int],
    cats: dict[str, dict[str, str]],
    dim_id: str,
    order: list[str],
) -> str:
    """从维度索引获取标签。"""
    if dim_id not in cats:
        return ""
    idx = str(idx_dict.get(dim_id, 0))
    return cats[dim_id].get(idx, idx)


def _batch_insert(conn: sqlite3.Connection, table: str, cols: list[str], rows: list[tuple]) -> None:
    """批量插入并立即提交。

    大响应解析可能耗时数十秒，若进程在解析中途崩溃，
    不提交会导致已解析的数据全部丢失。每批提交确保增量持久化。
    """
    quoted = ", ".join(f'"{c}"' for c in cols)
    placeholders = ", ".join("?" for _ in cols)
    conn.executemany(
        f'INSERT OR IGNORE INTO "{table}" ({quoted}) VALUES ({placeholders})',
        rows,
    )
    conn.commit()


# ═══════════════════════════════════════════════════════════════════════════════
# 真实牛肉贸易：DS-045409 (EU trade by CN8) — 独立表 euro_beef_trade，不降级食品
#
# 相对原 fetch_eurostat_comext 的关键修正：
# 1. 使用 Comext 专用端点 /api/comext/dissemination（原 /api/dissemination/... 对
#    Comext 数据集已迁移，DS-045409 返回 404 → 旧逻辑降级到 SITC 食品大类，污染「牛肉」语义）。
# 2. DS-045409 的 product 维度是 CN8（8 位 Combined Nomenclature），并非 HS6。
#    牛肉相关章节前缀：0201 鲜冷牛肉及杂碎 / 0202 冷冻牛肉及杂碎 /
#    0206 鲜冷冻牛杂碎 / 1502 牛脂。
# 3. 仅保留牛肉 CN8 行写入独立表 euro_beef_trade，绝不降级到 SITC 食品大类，
#    保证「牛肉」字段单源、语义纯净（守数据真实性红线）。
# ═══════════════════════════════════════════════════════════════════════════════
# 真实牛肉贸易：DS-045409 (EU trade by CN8) — 独立表 euro_beef_trade
#
# 2026-09-08 联机实测 Eurostat COMEXT API 确认的关键事实（修正旧实现三处致命错配）：
# 1. Comext 专用端点 /api/comext/dissemination（主 /api/dissemination 对 Comext 返回 404）。
# 2. DS-045409 product 维度为 CN8（8 位 Combined Nomenclature），但 API **不支持 `*` 通配**；
#    精确 4 位章级码（0201/0202/0206/1502）是合法过滤且已聚合，直接用作产品线最合适，
#    无需枚举数百个 8 位码，也规避了通配导致的 413。
# 3. 度量维度名为 `indicators`（非 `unit`），取值 VALUE_IN_EUROS / QUANTITY_IN_100KG /
#    SUPPLEMENTARY_QUANTITY —— 仅保留 VALUE_IN_EUROS（货币额），避免与数量混源。
# 4. 该数据集 **无年度(freq=A)数据**，仅月度(freq=M)；且最近数月因发布滞后为空。
#    取最近 60 个月月度，按 (章, flow, 年) 求和得 EU 年度总量；当前进行年（最新年）不入库。
# 5. reporter=EU27_2020 聚合在本数据集 **无数据**(values=0)；正确做法是对 27 个成员国
#    reporter 各自拉取 partner=WORLD（对全球总贸易），再按 (章, flow, 年) 求和得 EU 总量。
# 6. 单源保证：仅牛肉章、仅 EUR、绝不降级到 SITC 食品大类；不可达/404/超时诚实返回空。

SOURCE_BEEF = "europe_comext_beef"
COMEXT_BASE = "https://ec.europa.eu/eurostat/api/comext/dissemination/statistics/1.0/data"
DATASET_BEEF = "DS-045409"

# 牛肉相关 CN8 章节（4 位章级码，合法 COMEXT product 过滤码；已聚合到章级，足够「按产品」图表）
BEEF_CHAPTERS = ("0201", "0202", "0206", "1502")
BEEF_CHAPTER_NAMES = {
    "0201": "鲜或冷藏牛肉及食用杂碎",
    "0202": "冷冻牛肉及食用杂碎",
    "0206": "鲜冷冻牛杂碎",
    "1502": "牛脂",
}
# EU27（2020 基准）成员国 reporter 码（COMEXT reportergeo），用于汇总 EU 总量
EU27_REPORTERS = (
    "AT",
    "BE",
    "BG",
    "HR",
    "CY",
    "CZ",
    "DK",
    "EE",
    "FI",
    "FR",
    "DE",
    "GR",
    "HU",
    "IE",
    "IT",
    "LV",
    "LT",
    "LU",
    "MT",
    "NL",
    "PL",
    "PT",
    "RO",
    "SK",
    "SI",
    "ES",
    "SE",
)
PARTNER_WORLD = "WORLD"
INDICATOR_EUR = "VALUE_IN_EUROS"
_TABLE_COLUMNS_BEEF = ["product", "flow", "time", "value", "unit", "reporter", "partner"]


def _is_beef_chapter(product: str) -> bool:
    """判断产品线是否属于牛肉章节（4 位章级码；8 位 CN8 取前缀亦可）。"""
    p = (product or "").strip()
    return p[:4] in BEEF_CHAPTERS


def _ensure_beef_table(conn: sqlite3.Connection, source_db_path: str | None = None) -> None:
    """确保 euro_beef_trade 表存在（与 comext_beef_trade 同构，独立不混）。"""
    cur = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='euro_beef_trade'")
    if cur.fetchone():
        existing = {row[1] for row in conn.execute("PRAGMA table_info(euro_beef_trade)")}
        if set(_TABLE_COLUMNS_BEEF).issubset(existing):
            return
        logger.warning("euro_beef_trade schema mismatch, recreating")
        if source_db_path:
            backup_db(source_db_path, "euro_beef_schema_drop")
        conn.execute("DROP TABLE IF EXISTS euro_beef_trade")

    col_defs = [f'"{c}" TEXT' for c in _TABLE_COLUMNS_BEEF[:-1]] + [f'"{_TABLE_COLUMNS_BEEF[-1]}" REAL']
    conn.execute(f"CREATE TABLE IF NOT EXISTS euro_beef_trade ({', '.join(col_defs)})")
    # 幂等保障：同一 (章, flow, 年, reporter, partner) 唯一，增量重跑不重复写
    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_euro_beef ON euro_beef_trade(product, flow, time, reporter, partner)"
    )
    conn.commit()


def _decode_and_accumulate(payload: dict, sums: dict, counts: dict, year_months: dict) -> None:
    """解析单个成员国 payload，把 (章, flow, 年) 的 EUR 月度值累加进共享 dict。

    单源保证：仅牛肉章、仅 VALUE_IN_EUROS（货币额），跳过数量度量与非牛肉章。
    year_months: 记录每年出现过的月份集合，用于后续剔除不满 12 月的未完整年。
    """
    order, cats, sizes = _parse_dims(payload)
    dims = payload.get("dimension", {})
    values = payload.get("value", {})
    for idx_str, val in values.items():
        flat_idx = int(idx_str)
        idx_dict = _decode_flat(flat_idx, order, sizes)
        row_data: dict[str, Any] = {}
        for dim_id in order:
            col = dim_id.lower().replace("-", "_")[:30]
            cat_idx = idx_dict.get(dim_id, 0)
            # 取维度实际编码（如 "0201" / "1" / "VALUE_IN_EUROS"），而非展示标签
            index_map = dims.get(dim_id, {}).get("category", {}).get("index", {})
            code = (
                list(index_map.keys())[cat_idx] if index_map else cats.get(dim_id, {}).get(str(cat_idx), str(cat_idx))
            )
            row_data[col] = code
        product = row_data.get("product", "")
        if not _is_beef_chapter(product):
            continue
        # 度量维度为 indicators（非 unit）；仅保留货币价值行，避免与数量混源
        measure = row_data.get("indicators") or row_data.get("unit", "")
        if INDICATOR_EUR.lower() not in measure.lower():
            continue
        flow = row_data.get("flow", "")
        if flow not in ("1", "2"):
            continue
        time_val = row_data.get("time", "")
        if not time_val or len(time_val) < 4:
            continue
        year = time_val[:4]
        value = _sfloat(val)
        if value is None:
            continue
        key = (product, flow, year)
        sums[key] = sums.get(key, 0.0) + value
        counts[key] = counts.get(key, 0) + 1
        year_months.setdefault(year, set()).add(time_val)


async def _fetch_one_payload(session: aiohttp.ClientSession, url: str) -> dict:
    """单次 GET，返回 JSON payload；非 200 抛 RuntimeError（由调用方决定重试/跳过）。"""
    async with session.get(url) as resp:
        if resp.status != 200:
            raise RuntimeError(f"HTTP {resp.status}")
        return await resp.json()


async def fetch_eurostat_comext_beef(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 Eurostat COMEXT 拉取真实牛肉贸易（DS-045409 CN8 章级）写入 euro_beef_trade。

    对 27 个 EU 成员国 reporter 各自拉取 partner=WORLD 的月度数据，按 (章, flow, 年)
    求和得到 EU 总量，聚合成年度（value 以百万 EUR 计）。单源保证：仅牛肉章、仅
    VALUE_IN_EUROS、绝不降级 SITC 食品大类。不可达 / 404 / 超时 → 诚实返回空，不留食品数据。
    """
    conn = sqlite3.connect(source_db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS fetch_state (
                source TEXT, dataset TEXT, slice_key TEXT,
                completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
                updated_at TEXT, last_data_date TEXT DEFAULT '',
                PRIMARY KEY (source, dataset, slice_key)
            )
            """
        )
    except Exception:
        pass

    _ensure_beef_table(conn, source_db_path)

    # 已入库的完整年（time 列为年份字符串，如 "2025"）
    existing_years: set[int] = set()
    for (t,) in conn.execute("SELECT DISTINCT time FROM euro_beef_trade"):
        if t and str(t).isdigit():
            existing_years.add(int(t))

    now = datetime.now()
    current_year = now.year

    if full_refresh:
        # 全量重拉：清空后重写所有完整年（上游可能修订历史值）
        conn.execute("DELETE FROM euro_beef_trade")
        conn.commit()
        last_period = 60
        logger.info("Eurostat Comext Beef: full_refresh — 重拉最近 %s 个月", last_period)
    else:
        if existing_years:
            max_year = max(existing_years)
            if max_year >= current_year - 1:
                # 最近一个可成年的年份已入库；当前年尚在进行、不可能完整 → 无新增可拉
                logger.info(
                    "Eurostat Comext Beef: 已是最新完整年(%s)，跳过增量拉取（当前年 %s 尚不完整）",
                    max_year,
                    current_year,
                )
                conn.close()
                return {"inserted": 0, "skipped": 1, "errors": 0}
            # 增量：仅拉取缺失的完整年窗口（gap 年数 + 缓冲），覆盖 [max_year+1, current_year-1]
            gap = current_year - max_year
            last_period = min(60, max(24, (gap + 1) * 12))
            logger.info(
                "Eurostat Comext Beef: 增量拉取，缺失完整年至多 %s 个，lastTimePeriod=%s",
                gap,
                last_period,
            )
        else:
            # 首次拉取：拉最近 60 个月
            last_period = 60
            logger.info("Eurostat Comext Beef: 首次拉取 lastTimePeriod=%s", last_period)

    sums: dict[tuple, float] = {}
    counts: dict[tuple, int] = {}
    year_months: dict[str, set] = {}
    any_failure = False
    max_retries = 4
    timeout = aiohttp.ClientTimeout(total=120)

    # 单章 × 单成员国 × 月度请求体积可控（4 章 / 多国同拉会 413）；
    # 逐 (成员国 × 章节) 拉取，聚合成 EU 年度总量。
    # last_period 来自上方决策：首次/全量=60，增量按缺失年数窗口（≥24）截断，避免过度拉取。
    async with guarded_session(timeout=timeout) as session:
        for reporter in EU27_REPORTERS:
            for chapter in BEEF_CHAPTERS:
                url = (
                    f"{COMEXT_BASE}/{DATASET_BEEF}?format=JSON&lang=en"
                    f"&product={chapter}&reporter={reporter}&partner={PARTNER_WORLD}"
                    f"&freq=M&lastTimePeriod={last_period}"
                )
                for attempt in range(max_retries):
                    try:
                        payload = await _fetch_one_payload(session, url)
                        _decode_and_accumulate(payload, sums, counts, year_months)
                        break
                    except (aiohttp.ClientError, asyncio.TimeoutError, OSError, RuntimeError) as exc:
                        # 404/413 等确定性错误重试一次后即跳过该 (reporter,chapter)；
                        # 连接级抖动重试 max_retries 次。
                        if isinstance(exc, RuntimeError) and attempt >= 1:
                            logger.warning("Eurostat Comext Beef: %s/%s skipped (%s)", reporter, chapter, exc)
                            any_failure = True
                            break
                        if attempt < max_retries - 1:
                            await asyncio.sleep(0.5 * (attempt + 1))
                            continue
                        logger.warning("Eurostat Comext Beef: %s/%s failed (%s)", reporter, chapter, exc)
                        any_failure = True
                        break
                # 礼貌性限速，避免触发 Eurostat 限流
                await asyncio.sleep(0.3)
            await asyncio.sleep(0.2)

    if not sums:
        logger.warning("Eurostat Comext Beef: 0 beef rows across all reporters, NOT marking completed")
        conn.commit()
        try:
            _last = get_last_date(conn, "euro_beef_trade", "time")
            record_fetch_meta(conn, "eurostat_comext_beef", last_date=_last, row_count=0)
        except Exception as _e:
            logger.warning("Swallowed (non-fatal): %s", _e, exc_info=True)
        conn.close()
        return {"inserted": 0, "skipped": 0, "errors": 1 if any_failure else 0}

    # 仅保留满 12 月的完整年（剔除当前进行年 / 不完整的采集起始年，避免误导）
    complete_years = {y for y, ms in year_months.items() if len(ms) >= 12}
    rows: list[tuple] = []
    for (product, flow, year), value in sums.items():
        if year not in complete_years:
            continue
        if not full_refresh and int(year) in existing_years:
            # 增量：跳过已入库年，仅写入新出现的完整年，避免重复写与资源浪费
            continue
        rows.append(
            (
                product,
                flow,
                year,
                round(value / 1_000_000, 2),  # 百万 EUR
                "百万 EUR",
                "EU27",
                PARTNER_WORLD,
            )
        )
    _batch_insert(conn, "euro_beef_trade", _TABLE_COLUMNS_BEEF, rows)
    count = len(rows)
    conn.execute(
        "INSERT OR REPLACE INTO fetch_state(source,dataset,slice_key,completed,row_count,updated_at) "
        "VALUES(?,?,?,1,?,datetime('now'))",
        (SOURCE_BEEF, DATASET_BEEF, "all", count),
    )
    conn.commit()
    try:
        _last = get_last_date(conn, "euro_beef_trade", "time")
        record_fetch_meta(conn, "eurostat_comext_beef", last_date=_last, row_count=count)
    except Exception as _e:
        logger.warning("Swallowed (non-fatal): %s", _e, exc_info=True)
    conn.close()
    return {"inserted": count, "skipped": 0, "errors": 0}
