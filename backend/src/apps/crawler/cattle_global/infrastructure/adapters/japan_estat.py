"""Japan e-Stat API 数据获取适配器。

数据来源：
- 主: e-Stat API v3.0 (https://api.e-stat.go.jp/rest/3.0/app/json/)
  - 统计表: MAFF（农林水产省）畜产统计数据
  - 涵盖: 牛肉生产、价格、贸易、存栏等
- 降级: UN Comtrade

写入 cattle_japan.db（与 japan_maff.py 共享同一数据库，但表名不同）。
"""

from __future__ import annotations

import asyncio
import json
import logging
import os as _os
import sqlite3
from pathlib import Path
from typing import Any

import aiohttp

logger = logging.getLogger(__name__)

SOURCE_NAME = "japan_estat"

# ── e-Stat API 配置 ──────────────────────────────────────────────────

_ESTAT_BASE: str = "https://api.e-stat.go.jp/rest/3.0/app/json"

# 默认 appId（测试用，后续替换为正式 appId）
_DEFAULT_APP_ID: str = "YOUR_APP_ID_HERE"

# statsField: 04 = 农林业/渔业（MAFF 领域）
_STATS_FIELD: str = "04"

# MAFF 政府统计代码（5位机构码 + 8位统计码）
# 00500 = 农林水产省
_STATS_CODE: str = "00500"

# ── 牛肉相关统计表 ID（MAFF 畜产统计）─────────────────────────────────
# 这些 ID 需要实际调用 getStatsList 确认后填入。
# 以下为 e-Stat 中 MAFF 畜产领域常见的统计表 ID 示例格式：
# 格式: 10位数字，如 "0003065345"
_ESTAT_STATS_IDS: list[dict[str, str]] = [
    {
        "id": "0003065345",
        "name": "Cattle Slaughter Statistics",
        "name_ja": "牛と畜統計",
        "category": "slaughter",
        "desc": "肉牛屠宰头数、胴体重量统计（月度/年度）",
    },
    # 以下为需要进一步确认的候选 ID，可通过 getStatsList 搜索确认：
    # {"id": "0003XXXXXX", "name": "Livestock Production", "category": "production"},
    # {"id": "0003XXXXXX", "name": "Beef Price Statistics", "category": "price"},
    # {"id": "0003XXXXXX", "name": "Cattle Inventory", "category": "inventory"},
]

# ── 牛肉相关搜索关键词（用于 getStatsList 搜索）───────────────────────

_SEARCH_KEYWORDS: list[str] = [
    "牛 と畜",
    "牛肉 生産",
    "肉用牛 価格",
    "畜産 統計",
    "牛 飼養頭数",
    "牛肉 輸入",
    "牛肉 輸出",
]

# ── DDL 定义 ────────────────────────────────────────────────────────

_ESTAT_SLAUGHTER_DDL: str = """
CREATE TABLE IF NOT EXISTS japan_estat_slaughter (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    area TEXT NOT NULL DEFAULT '全国',
    category TEXT NOT NULL DEFAULT '',
    head_count INTEGER DEFAULT 0,
    carcass_weight_kg REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, area, category)
)
"""

_ESTAT_PRODUCTION_DDL: str = """
CREATE TABLE IF NOT EXISTS japan_estat_production (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    area TEXT NOT NULL DEFAULT '全国',
    category TEXT NOT NULL DEFAULT '',
    production_kg REAL,
    head_count INTEGER DEFAULT 0,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, area, category)
)
"""

_ESTAT_PRICE_DDL: str = """
CREATE TABLE IF NOT EXISTS japan_estat_price (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    area TEXT NOT NULL DEFAULT '全国',
    category TEXT NOT NULL DEFAULT '',
    price_jpy_per_kg REAL,
    price_jpy_per_head REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, area, category)
)
"""

_ESTAT_INVENTORY_DDL: str = """
CREATE TABLE IF NOT EXISTS japan_estat_inventory (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    area TEXT NOT NULL DEFAULT '全国',
    category TEXT NOT NULL DEFAULT '',
    head_count INTEGER DEFAULT 0,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, area, category)
)
"""

_ESTAT_TRADE_DDL: str = """
CREATE TABLE IF NOT EXISTS japan_estat_trade (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    flow TEXT NOT NULL DEFAULT 'import',
    partner TEXT NOT NULL DEFAULT '',
    product TEXT NOT NULL DEFAULT 'Beef',
    quantity_kg REAL,
    value_jpy REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, flow, partner, product)
)
"""

# ── ISO2 → UN M49（用于 Comtrade 降级）───────────────────────────────

_ISO2_TO_M49: dict[str, int] = {
    "USA": 842, "JPN": 392, "KOR": 410, "CHN": 156, "CAN": 124,
    "MEX": 484, "BRA": 76, "ARG": 32, "AUS": 36, "NZL": 554,
    "PRY": 600, "IND": 356, "ZAF": 710, "RUS": 643, "CHL": 152,
    "ISR": 376, "VNM": 704, "MYS": 458, "EGY": 818, "IDN": 360,
    "SAU": 682, "ARE": 784, "KWT": 414, "QAT": 634, "EUU": 918,
}

# 日本主要牛肉进口来源
_JAPAN_SUPPLIERS: list[str] = ["AUS", "USA", "NZL", "CAN", "MEX"]


# ── 主入口 ──────────────────────────────────────────────────────────

async def fetch_japan_estat(
    source_db_path: str,
    full_refresh: bool = False,
) -> dict[str, int]:
    """从 e-Stat API 拉取日本畜产统计数据和 UN Comtrade 贸易数据。

    Args:
        source_db_path: 源 DB 路径（cattle_japan.db）
        full_refresh: 是否全量刷新

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import _load_env

    _load_env()
    app_id: str = _os.environ.get("ESTAT_APP_ID", _DEFAULT_APP_ID)
    proxy_url: str | None = _os.environ.get("PROXY_HTTP") or _os.environ.get("HTTP_PROXY") or None

    db_path = Path(source_db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")

    total_inserted, total_skipped, total_errors = 0, 0, 0

    try:
        # 建表
        conn.execute(_ESTAT_SLAUGHTER_DDL)
        conn.execute(_ESTAT_PRODUCTION_DDL)
        conn.execute(_ESTAT_PRICE_DDL)
        conn.execute(_ESTAT_INVENTORY_DDL)
        conn.execute(_ESTAT_TRADE_DDL)
        conn.commit()

        timeout = aiohttp.ClientTimeout(total=120)
        headers = {"User-Agent": "cattle-global/1.0", "Accept": "application/json"}

        async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:

            # ── Phase A: e-Stat API 统计表搜索 ──
            ins, skp, err = await _fetch_estat_stats_list(
                session, app_id, proxy_url
            )
            total_inserted += ins
            total_skipped += skp
            total_errors += err

            # ── Phase B: e-Stat API 统计数据获取 ──
            for stats_info in _ESTAT_STATS_IDS:
                ins, skp, err = await _fetch_estat_stats_data(
                    session, app_id, stats_info, conn, proxy_url
                )
                total_inserted += ins
                total_skipped += skp
                total_errors += err

            # ── Phase C: Comtrade 降级 —— 日本进口数据 ──
            for supplier in _JAPAN_SUPPLIERS:
                for hs_code, hs_desc in [
                    ("0201", "Beef Fresh/Chilled"),
                    ("0202", "Beef Frozen"),
                ]:
                    try:
                        ins, skp, err = await _fetch_comtrade_import(
                            session, "JPN", supplier, hs_code, hs_desc,
                            conn, "japan_estat_trade", proxy_url,
                        )
                        total_inserted += ins
                        total_skipped += skp
                        total_errors += err
                    except Exception as exc:
                        logger.debug("Japan e-Stat Comtrade %s→JPN: %s", supplier, exc)
                        total_errors += 1

    finally:
        conn.close()

    logger.info(
        "Japan e-Stat fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted, total_skipped, total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


# ── e-Stat API 子函数 ────────────────────────────────────────────────

async def _fetch_estat_stats_list(
    session: aiohttp.ClientSession,
    app_id: str,
    proxy_url: str | None = None,
) -> tuple[int, int, int]:
    """搜索 e-Stat 中 MAFF 畜产相关的统计表。

    使用 getStatsList API 获取可用统计表列表。
    """
    if app_id == _DEFAULT_APP_ID:
        logger.info("Japan e-Stat: using default appId, skipping stats list search")
        return 0, 0, 0

    inserted, skipped, errors = 0, 0, 0

    for keyword in _SEARCH_KEYWORDS:
        try:
            params = {
                "appId": app_id,
                "searchWord": keyword,
                "statsField": _STATS_FIELD,
                "limit": 100,
                "lang": "J",
            }
            async with session.get(
                f"{_ESTAT_BASE}/getStatsList", params=params, proxy=proxy_url
            ) as resp:
                if resp.status != 200:
                    logger.warning(
                        "e-Stat getStatsList '%s' returned %d", keyword, resp.status
                    )
                    errors += 1
                    continue

                data = await resp.json()
                stats_list = data.get("GET_STATS_LIST", {}).get("DATALIST_INF", {})
                table_infos = stats_list.get("TABLE_INF", [])

                if isinstance(table_infos, dict):
                    table_infos = [table_infos]

                for tbl in table_infos:
                    sid = tbl.get("@id", "")
                    title = tbl.get("STATISTICS_NAME", "")
                    logger.info(
                        "e-Stat found: id=%s, title=%s, keyword=%s",
                        sid, title, keyword,
                    )
                inserted += len(table_infos)

                await asyncio.sleep(1)

        except Exception as exc:
            logger.debug("e-Stat getStatsList '%s' error: %s", keyword, exc)
            errors += 1

    return inserted, skipped, errors


async def _fetch_estat_stats_data(
    session: aiohttp.ClientSession,
    app_id: str,
    stats_info: dict[str, str],
    conn: sqlite3.Connection,
    proxy_url: str | None = None,
) -> tuple[int, int, int]:
    """从 e-Stat API 获取指定统计表的数据并写入 DB。

    Args:
        session: aiohttp session
        app_id: e-Stat appId
        stats_info: {"id": "...", "name": "...", "category": "..."}
        conn: sqlite3 连接
        proxy_url: 代理 URL

    Returns:
        (inserted, skipped, errors)
    """
    if app_id == _DEFAULT_APP_ID:
        return 0, 0, 0

    stats_id: str = stats_info["id"]
    category: str = stats_info.get("category", "unknown")

    # 确定目标表
    table_map: dict[str, str] = {
        "slaughter": "japan_estat_slaughter",
        "production": "japan_estat_production",
        "price": "japan_estat_price",
        "inventory": "japan_estat_inventory",
        "trade": "japan_estat_trade",
    }
    table_name: str = table_map.get(category, "japan_estat_production")

    inserted, skipped, errors = 0, 0, 0
    start_position = 1
    max_pages = 50  # 防止无限循环

    for _page in range(max_pages):
        try:
            params: dict[str, Any] = {
                "appId": app_id,
                "statsDataId": stats_id,
                "lang": "J",
                "metaGetFlg": "Y",
                "startPosition": start_position,
                "limit": 100000,
            }
            async with session.get(
                f"{_ESTAT_BASE}/getStatsData", params=params, proxy=proxy_url
            ) as resp:
                if resp.status != 200:
                    logger.warning(
                        "e-Stat getStatsData %s returned %d", stats_id, resp.status
                    )
                    errors += 1
                    break

                data = await resp.json()
                stat_data = data.get("GET_STATS_DATA", {}).get("STATISTICAL_DATA", {})

                # 解析数据
                table_inf = stat_data.get("TABLE_INF", {})
                class_inf = stat_data.get("CLASS_INF", {})
                data_inf = stat_data.get("DATA_INF", {})

                # 解析 VALUE 数组
                values = _parse_estat_values(data_inf, class_inf)

                for row in values:
                    try:
                        _upsert_estat_row(conn, table_name, category, row)
                        inserted += 1
                    except sqlite3.IntegrityError:
                        skipped += 1
                    except Exception as exc:
                        logger.debug("e-Stat insert error: %s", exc)
                        errors += 1

                # 检查是否有更多页
                next_key = data.get("GET_STATS_DATA", {}).get("STATISTICAL_DATA", {}).get("RESULT_INF", {}).get("NEXT_KEY")
                if not next_key:
                    break
                start_position = int(next_key)

                await asyncio.sleep(1)

        except Exception as exc:
            logger.warning("e-Stat getStatsData %s error: %s", stats_id, exc)
            errors += 1
            break

    conn.commit()
    logger.info(
        "e-Stat data %s → %s: inserted=%d, skipped=%d, errors=%d",
        stats_id, table_name, inserted, skipped, errors,
    )
    return inserted, skipped, errors


def _parse_estat_values(data_inf: dict, class_inf: dict) -> list[dict[str, Any]]:
    """解析 e-Stat API 返回的 DATA_INF/VALUE 结构。

    e-Stat 响应格式：
    {
      "CLASS_INF": {
        "CLASS_OBJ": [
          {"@id": "tab", "@name": "表章項目", "CLASS": [...]},
          {"@id": "cat01", "@name": "分類事項01", "CLASS": [...]},
          {"@id": "time", "@name": "時間軸", "CLASS": [...]},
          {"@id": "area", "@name": "地域", "CLASS": [...]},
        ]
      },
      "DATA_INF": {
        "VALUE": [
          {"@tab": "100", "@cat01": "001", "@time": "2023000000", "@area": "00000", "$": "12345"},
          ...
        ]
      }
    }

    Returns:
        [{tab, cat01, time, area, value}, ...]
    """
    results: list[dict[str, Any]] = []

    # 构建 CLASS 映射（code → name）
    class_map: dict[str, dict[str, str]] = {}
    class_objs = class_inf.get("CLASS_OBJ", [])
    if isinstance(class_objs, dict):
        class_objs = [class_objs]
    for obj in class_objs:
        obj_id = obj.get("@id", "")
        classes = obj.get("CLASS", [])
        if isinstance(classes, dict):
            classes = [classes]
        mapping: dict[str, str] = {}
        for cls in classes:
            code = cls.get("@code", "")
            name = cls.get("@name", "")
            mapping[code] = name
        class_map[obj_id] = mapping

    values = data_inf.get("VALUE", [])
    if isinstance(values, dict):
        values = [values]

    for val in values:
        row: dict[str, Any] = {}
        # 提取各维度
        for key, raw in val.items():
            if key == "$":
                row["value"] = raw
            elif key.startswith("@"):
                dim = key[1:]  # 去掉 @ 前缀
                row[dim] = raw
                # 尝试获取名称
                name_key = f"{dim}_name"
                if dim in class_map:
                    row[name_key] = class_map[dim].get(raw, raw)

        results.append(row)

    return results


def _upsert_estat_row(
    conn: sqlite3.Connection,
    table_name: str,
    category: str,
    row: dict[str, Any],
) -> None:
    """将 e-Stat 数据行写入对应的表中。

    根据 category 不同，写入的表和字段也不同。
    """
    # 从 e-Stat 数据中提取通用字段
    time_code = row.get("time", "")
    area = row.get("area_name", row.get("area", "全国"))
    tab_name = row.get("tab_name", row.get("tab", ""))
    cat01_name = row.get("cat01_name", row.get("cat01", ""))
    value_str = row.get("value", "")

    # 格式化日期：e-Stat 时间格式 "2023000000" → "2023-01-01"
    date = _format_estat_time(time_code)

    try:
        val = float(value_str) if value_str else 0.0
    except (ValueError, TypeError):
        val = 0.0

    if category == "slaughter":
        conn.execute(
            f"""INSERT INTO {table_name} (date, area, category, head_count, carcass_weight_kg)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(date, area, category) DO UPDATE SET
                head_count=excluded.head_count,
                carcass_weight_kg=excluded.carcass_weight_kg""",
            (date, area, tab_name or cat01_name, int(val), val),
        )
    elif category == "production":
        conn.execute(
            f"""INSERT INTO {table_name} (date, area, category, production_kg)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(date, area, category) DO UPDATE SET
                production_kg=excluded.production_kg""",
            (date, area, tab_name or cat01_name, val),
        )
    elif category == "price":
        conn.execute(
            f"""INSERT INTO {table_name} (date, area, category, price_jpy_per_kg)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(date, area, category) DO UPDATE SET
                price_jpy_per_kg=excluded.price_jpy_per_kg""",
            (date, area, tab_name or cat01_name, val),
        )
    elif category == "inventory":
        conn.execute(
            f"""INSERT INTO {table_name} (date, area, category, head_count)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(date, area, category) DO UPDATE SET
                head_count=excluded.head_count""",
            (date, area, tab_name or cat01_name, int(val)),
        )


def _format_estat_time(time_code: str) -> str:
    """将 e-Stat 时间编码转换为 ISO 日期字符串。

    格式示例：
    - "2023000000" → "2023-01-01" (年度)
    - "2023010000" → "2023-01-01" (月度)
    - "2023010100" → "2023-01-01" (日度)
    """
    if not time_code:
        return ""
    tc = str(time_code).strip()
    if len(tc) >= 4:
        year = tc[:4]
        month = tc[4:6] if len(tc) >= 6 else "01"
        day = tc[6:8] if len(tc) >= 8 else "01"
        # 无效月份/日期用 01 替代
        try:
            m = int(month)
            if m < 1 or m > 12:
                month = "01"
        except ValueError:
            month = "01"
        try:
            d = int(day)
            if d < 1 or d > 31:
                day = "01"
        except ValueError:
            day = "01"
        return f"{year}-{month}-{day}"
    return tc


# ── Comtrade 降级（共享逻辑）──────────────────────────────────────────

async def _fetch_comtrade_import(
    session: aiohttp.ClientSession,
    reporter: str,
    partner: str,
    hs_code: str,
    hs_desc: str,
    conn: sqlite3.Connection,
    table: str,
    proxy_url: str | None = None,
) -> tuple[int, int, int]:
    """从 UN Comtrade 获取进口数据（降级数据源）."""
    reporter_m49 = _ISO2_TO_M49.get(reporter)
    partner_m49 = _ISO2_TO_M49.get(partner)
    if not reporter_m49 or not partner_m49:
        return 0, 0, 1

    url = "https://comtradeapi.un.org/public/v1/preview/C/A/HS"
    params = {
        "reporterCode": str(reporter_m49),
        "partnerCode": str(partner_m49),
        "cmdCode": hs_code,
        "flowCode": "M",
        "period": "2024",
    }

    async with session.get(url, params=params, proxy=proxy_url) as resp:
        if resp.status == 429:
            await asyncio.sleep(3)
            return 0, 0, 1
        if resp.status != 200:
            return 0, 0, 1
        raw_text = await resp.text()
        data = json.loads(raw_text)

    inserted, skipped, errors = 0, 0, 0
    for record in data.get("data", []) or []:
        year = record.get("period", "")
        if not year:
            continue
        try:
            conn.execute(
                f"INSERT INTO {table} (date, flow, partner, product, quantity_kg, value_jpy) "
                "VALUES (?, 'import', ?, ?, ?, ?) "
                "ON CONFLICT(date, flow, partner, product) DO UPDATE SET "
                "quantity_kg=excluded.quantity_kg, value_jpy=excluded.value_jpy",
                (
                    f"{year}-01-01",
                    partner,
                    hs_desc,
                    _sfloat(record.get("netWgt")),
                    _sfloat(record.get("primaryValue")),
                ),
            )
            inserted += 1
        except sqlite3.IntegrityError:
            skipped += 1
        except Exception as exc:
            logger.debug("Comtrade insert: %s", exc)
            errors += 1

    conn.commit()
    return inserted, skipped, errors


def _sfloat(val: Any) -> float | None:
    try:
        return float(val) if val is not None else None
    except (TypeError, ValueError):
        return None
