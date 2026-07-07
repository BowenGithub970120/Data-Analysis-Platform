"""FAO/OECD/OWID 数据获取适配器。

数据源状态：
- FAOSTAT: cattle_fao.db 已填充，API: https://fenixservices.fao.org/faostat/api/v1/
- OECD-FAO: cattle_oecd.db — SDMX API 适配器已实现
  API: https://sdmx.oecd.org/public/rest/data/OECD.TAD.ATM,DSD_AGR@DF_OUTLOOK_2026_2035
  6 国 (ARG/AUS/BRA/CAN/NZL/USA) × 55 商品 × 29 指标
- OWID: cattle_owid.db — GitHub CSV 适配器，注意：OWID 数据源已标记为低优先级

迁移自 cattle_global/src/import/import_fao_*.py + import_oecd.py。
"""

from __future__ import annotations

import hashlib
import logging
import sqlite3
from typing import Any

import aiohttp

logger = logging.getLogger(__name__)

# ═══════════════════════════════════════════════════════════════════════════════
# FAO Adapter
# ═══════════════════════════════════════════════════════════════════════════════

FAO_BASE_URL = "https://fenixservices.fao.org/faostat/api/v1/en"

# FAOSTAT domain codes and their descriptions
FAO_DOMAINS = {
    "QCL": "Production: Crops and livestock products (牛肉产量)",
    "QV": "Value of Agricultural Production (牛肉产值)",
    "QI": "Production Indices (存栏量)",
    "PP": "Producer Prices (生产者价格)",
}

# Item codes relevant to cattle/beef
BEEF_ITEM_CODES = [
    "00000867",  # Meat of cattle, fresh or chilled
    "00000870",  # Meat of cattle, frozen
    "00000866",  # Meat, cattle
    "00000947",  # Meat, beef and buffalo
]

# Area code for "World" — fetch global and top producers
FAO_AREA_CODES = [
    "5000",  # World
    "21",    # Argentina
    "25",    # Australia
    "18",    # Brazil
    "30",    # Canada
    "79",    # China
    "229",   # European Union
    "104",   # India
    "156",   # New Zealand
    "231",   # United States of America
    "234",   # Uruguay
]

FAO_HTTP_TIMEOUT = 120
FAO_HTTP_RETRIES = 3
FAO_PAGE_SIZE = 500


async def fetch_fao(source_db_path: str) -> dict:
    """从 FAOSTAT API v1 拉取牛肉相关数据写入源 DB。

    使用 aiohttp 异步请求，流式解析 JSON。
    每个 FAOSTAT domain_code 对应一张独立表。
    增量模式：通过 fetch_state 表跳过已完成的 domain。

    需要环境变量 FAO_API_TOKEN（Cognito JWT）用于认证。
    未配置时记录 WARNING 并优雅降级（跳过 FAO）。

    Args:
        source_db_path: 源 DB 路径（cattle_fao.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    # 确保 .env / .env.local 已加载
    from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import _load_env
    _load_env()

    SOURCE = "fao"
    total_inserted = 0
    total_skipped = 0
    total_errors = 0

    # 检查 FAO API Token
    import os as _os
    _fao_token = _os.environ.get("FAO_API_TOKEN", "").strip()
    if not _fao_token:
        logger.warning(
            "FAO: FAO_API_TOKEN environment variable not set, "
            "skipping all FAO downloads (graceful degradation)"
        )
        return {"inserted": 0, "skipped": len(FAO_DOMAINS), "errors": 0}

    conn = sqlite3.connect(source_db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")

    # 确保元数据表
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT,
            PRIMARY KEY (source, dataset, slice_key)
        )
    """)
    conn.commit()

    timeout = aiohttp.ClientTimeout(total=FAO_HTTP_TIMEOUT)
    headers = {
        "Accept": "application/json",
        "User-Agent": "cattle-global/1.0",
        "Authorization": f"Bearer {_fao_token}",
    }

    try:
        async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
            for domain_code, description in FAO_DOMAINS.items():
                table_name = f"faostat_{domain_code.lower()}"

                # 检查增量
                cur = conn.execute(
                    "SELECT completed FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
                    (SOURCE, domain_code, "latest"),
                )
                row = cur.fetchone()
                if row and row[0]:
                    logger.debug("FAO %s: already fetched, skip", domain_code)
                    total_skipped += 1
                    continue

                logger.info("FAO: fetching domain %s (%s)", domain_code, description)

                try:
                    rows = await _fetch_fao_domain(session, domain_code)
                    if not rows:
                        logger.warning("FAO %s: no data returned", domain_code)
                        conn.execute(
                            "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,0,datetime('now'))",
                            (SOURCE, domain_code, "latest"),
                        )
                        conn.commit()
                        continue

                    _ensure_table_dynamic(conn, table_name, rows[0])
                    count = _insert_rows(conn, table_name, rows)
                    conn.execute(
                        "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,?,datetime('now'))",
                        (SOURCE, domain_code, "latest", count),
                    )
                    conn.commit()
                    total_inserted += count
                    logger.info("FAO %s: %d rows written to %s", domain_code, count, table_name)

                except Exception as exc:
                    logger.error("FAO %s: fetch failed: %s", domain_code, exc)
                    total_errors += 1

    finally:
        conn.close()

    logger.info("FAO fetch complete: inserted=%d, skipped=%d, errors=%d", total_inserted, total_skipped, total_errors)
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


async def _fetch_fao_domain(
    session: aiohttp.ClientSession,
    domain_code: str,
) -> list[dict[str, Any]]:
    """拉取单个 FAOSTAT domain 的数据。

    使用 FAOSTAT API v1 分页接口：
    GET /faostat/api/v1/en/{domain_code}/QA?area_cs=FAO&item_cs=FAO&year_cs=FAO
    &show_codes=true&show_unit=true&show_flags=true&null_values=false
    &output_type=json

    然后按 area_codes 过滤相关国家 + World。
    """
    all_rows: list[dict[str, Any]] = []
    offset = 0

    for attempt in range(FAO_HTTP_RETRIES):
        try:
            while True:
                params = {
                    "area_cs": "FAO",
                    "item_cs": "FAO",
                    "year_cs": "FAO",
                    "show_codes": "true",
                    "show_unit": "true",
                    "show_flags": "true",
                    "null_values": "false",
                    "output_type": "json",
                    "offset": str(offset),
                    "limit": str(FAO_PAGE_SIZE),
                }
                url = f"{FAO_BASE_URL}/{domain_code}/QA"
                async with session.get(url, params=params) as resp:
                    if resp.status != 200:
                        raise RuntimeError(f"FAOSTAT API returned HTTP {resp.status}")
                    data = await resp.json()

                records = data.get("data", [])
                if not records:
                    break

                # 过滤牛肉相关 + 目标国家
                for record in records:
                    item_code = str(record.get("item_code", ""))
                    area_code = str(record.get("area_code", ""))
                    if item_code in BEEF_ITEM_CODES and area_code in FAO_AREA_CODES:
                        all_rows.append(record)

                # 检查是否还有更多页
                total = int(data.get("total", 0))
                offset += len(records)
                if offset >= total:
                    break

                logger.debug("FAO %s: page fetched, offset=%d/%d", domain_code, offset, total)

            break  # success, exit retry loop

        except Exception as exc:
            if attempt == FAO_HTTP_RETRIES - 1:
                raise
            logger.warning("FAO %s: retry %d/%d: %s", domain_code, attempt + 1, FAO_HTTP_RETRIES, exc)
            import asyncio
            await asyncio.sleep(2 ** attempt)

    return all_rows


# ═══════════════════════════════════════════════════════════════════════════════
# OECD Adapter
# ═══════════════════════════════════════════════════════════════════════════════

OECD_BASE_URL = "https://sdmx.oecd.org/public/rest/data"

# OECD SDMX dataflows relevant to beef/cattle
OECD_DATAFLOWS = {
    "meat_consumption": {
        "id": "OECD.KEI/DSD_MEAT@DF_MEAT_CONS",
        "table": "oecd_meat_consumption",
    },
    "meat_production": {
        "id": "OECD.KEI/DSD_MEAT@DF_MEAT_PROD",
        "table": "oecd_meat_production",
    },
    "agricultural_outlook": {
        "id": "OECD.AGROUTLOOK/DSD_AGROUTLOOK@DF_AGROUTLOOK",
        "table": "oecd_agro_outlook",
    },
}

# OECD country codes relevant to cattle
OECD_COUNTRIES = ["ARG", "AUS", "BRA", "CAN", "NZL", "USA", "WLD"]

OECD_HTTP_TIMEOUT = 120
OECD_HTTP_RETRIES = 3


async def fetch_oecd(source_db_path: str) -> dict:
    """从 OECD Data Explorer SDMX-JSON API 拉取牛肉相关数据写入源 DB。

    使用 aiohttp 异步请求 SDMX-JSON 格式。
    每个 dataflow 对应一张独立表。

    Args:
        source_db_path: 源 DB 路径（cattle_oecd.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    total_inserted = 0
    total_errors = 0

    conn = sqlite3.connect(source_db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")

    timeout = aiohttp.ClientTimeout(total=OECD_HTTP_TIMEOUT)
    headers = {
        "Accept": "application/vnd.sdmx.structure+json;version=1.0,application/json",
        "User-Agent": "cattle-global/1.0",
    }

    try:
        async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
            for flow_key, cfg in OECD_DATAFLOWS.items():
                flow_id = cfg["id"]
                table_name = cfg["table"]
                logger.info("OECD: fetching %s (%s)", flow_key, flow_id)

                try:
                    # SDMX REST API: /data/{dataflow_id}/......?format=jsondata
                    country_filter = "+".join(OECD_COUNTRIES)
                    url = (
                        f"{OECD_BASE_URL}/{flow_id}/"
                        f"{country_filter}.M/all?format=jsondata"
                    )

                    for attempt in range(OECD_HTTP_RETRIES):
                        try:
                            async with session.get(url) as resp:
                                if resp.status != 200:
                                    raise RuntimeError(f"OECD HTTP {resp.status}")
                                sdmx_data = await resp.json()
                            break
                        except Exception as exc:
                            if attempt == OECD_HTTP_RETRIES - 1:
                                raise
                            logger.warning(
                                "OECD %s: retry %d/%d: %s",
                                flow_key, attempt + 1, OECD_HTTP_RETRIES, exc,
                            )
                            import asyncio
                            await asyncio.sleep(2 ** attempt)

                    rows = _parse_oecd_sdmx(sdmx_data, flow_key)
                    if not rows:
                        logger.warning("OECD %s: no data parsed", flow_key)
                        continue

                    _ensure_table_dynamic(conn, table_name, rows[0])
                    count = _insert_rows(conn, table_name, rows)
                    total_inserted += count
                    logger.info("OECD %s: %d rows written to %s", flow_key, count, table_name)

                except Exception as exc:
                    logger.error("OECD %s: fetch failed: %s", flow_key, exc)
                    total_errors += 1

    finally:
        conn.close()

    logger.info("OECD fetch complete: inserted=%d, errors=%d", total_inserted, total_errors)
    return {"inserted": total_inserted, "skipped": 0, "errors": total_errors}


def _parse_oecd_sdmx(data: dict, flow_key: str) -> list[dict[str, Any]]:
    """解析 OECD SDMX-JSON 响应为扁平行列表。

    SDMX-JSON 结构：
    {
      "dataSets": [{
        "series": {"0:0:0:0": {"observations": {"0": [value, ...], ...}}}
      }],
      "structure": {
        "dimensions": {
          "series": [{"name": "FREQ", "values": [...]}, ...],
          "observation": [{"name": "TIME_PERIOD", "values": [...]}]
        }
      }
    }
    """
    rows: list[dict[str, Any]] = []

    try:
        structure = data.get("structure", {})
        dimensions = structure.get("dimensions", {})
        series_dims = dimensions.get("series", [])
        obs_dims = dimensions.get("observation", [])

        datasets = data.get("dataSets", [])
        if not datasets:
            return rows

        ds = datasets[0]
        series_data = ds.get("series", {})

        for series_key, series_val in series_data.items():
            # 解析 series key 的维度值
            dim_indices = [int(x) for x in series_key.split(":")]
            base_row: dict[str, Any] = {}
            for idx, dim_idx in enumerate(dim_indices):
                if idx < len(series_dims):
                    dim_name = series_dims[idx].get("name", f"dim_{idx}")
                    dim_values = series_dims[idx].get("values", [])
                    if dim_idx < len(dim_values):
                        base_row[dim_name] = dim_values[dim_idx].get("name", str(dim_idx))

            # 解析观测值
            observations = series_val.get("observations", {})
            for obs_idx_str, obs_value in observations.items():
                row = dict(base_row)
                # 时间维度
                if obs_dims:
                    obs_dim = obs_dims[0]
                    obs_dim_name = obs_dim.get("name", "TIME_PERIOD")
                    obs_dim_values = obs_dim.get("values", [])
                    obs_idx = int(obs_idx_str)
                    if obs_idx < len(obs_dim_values):
                        row[obs_dim_name] = obs_dim_values[obs_idx].get("name", obs_idx_str)

                # 值
                if isinstance(obs_value, list) and len(obs_value) > 0:
                    row["value"] = obs_value[0]
                else:
                    row["value"] = obs_value

                rows.append(row)

    except Exception as exc:
        logger.warning("OECD %s: SDMX parse error: %s", flow_key, exc)

    return rows


# ═══════════════════════════════════════════════════════════════════════════════
# Shared utilities
# ═══════════════════════════════════════════════════════════════════════════════


def _clean_col_name(name: str) -> str:
    """清理列名：去除特殊字符、空白。"""
    import re
    name = name.strip()
    name = re.sub(r"[^\w]+", "_", name)
    name = name.strip("_")
    return name or "col"


def _ensure_table_dynamic(conn: sqlite3.Connection, table_name: str, sample: dict) -> None:
    """基于样本数据动态建表（如果不存在）。"""
    cursor = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (table_name,),
    )
    if cursor.fetchone():
        return

    col_defs = []
    for key, val in sample.items():
        col_name = _clean_col_name(key)
        if col_name in ("index", "level_0"):
            continue
        if isinstance(val, (int, float)):
            col_defs.append(f'"{col_name}" REAL')
        else:
            col_defs.append(f'"{col_name}" TEXT')

    col_defs.append('"row_hash" TEXT PRIMARY KEY')
    create_sql = f'CREATE TABLE IF NOT EXISTS "{table_name}" ({", ".join(col_defs)})'
    conn.execute(create_sql)
    conn.commit()


def _insert_rows(conn: sqlite3.Connection, table: str, rows: list[dict]) -> int:
    """批量插入行（含 row_hash 去重）。"""
    count = 0
    for row in rows:
        stable = str(sorted(row.items()))
        rh = hashlib.md5(stable.encode("utf-8")).hexdigest()
        row["row_hash"] = rh

        cols = [c for c in row.keys() if c not in ("index", "level_0")]
        quoted = ", ".join(f'"{c}"' for c in cols)
        placeholders = ", ".join("?" for _ in cols)
        values = tuple(row.get(c) for c in cols)

        try:
            conn.execute(
                f'INSERT OR IGNORE INTO "{table}" ({quoted}) VALUES ({placeholders})',
                values,
            )
            count += 1
        except Exception as exc:
            logger.debug("Insert error: %s", exc)

    conn.commit()
    return count
