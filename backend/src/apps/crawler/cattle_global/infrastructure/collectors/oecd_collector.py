"""OECD MEAT_CONSUMP 数据采集器。

从 OECD-FAO Agricultural Outlook 获取主要国家牛肉人均消费量数据（含历史+预测）。

数据来源：OECD SDMX REST API（直接 HTTP，不依赖 pandasdmx）。
使用 OECD SDMX JSON REST API 获取 MEAT_CONSUMP 数据集。

写入 cattle_global.db 的 oecd_meat_consumption 表。

修复说明（2026-07-16）：
  原代码依赖 pandasdmx 包，该包依赖 pydantic v1，与项目使用的 pydantic v2 冲突
  导致 ImportError: cannot import name 'DictError' from 'pydantic'。
  修复方案：直接使用 aiohttp 调用 OECD SDMX REST API。
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import datetime, timezone

import aiohttp

from backend.core.config import settings
from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.domain.value_objects import DataSourceType
from backend.src.apps.crawler.cattle_global.infrastructure.base_collector import BaseCollector

logger = logging.getLogger(__name__)

# ── 目标国家列表 ────────────────────────────────────────────────────────────────
TARGET_COUNTRIES: dict[str, str] = {
    "USA": "美国",
    "BRA": "巴西",
    "ARG": "阿根廷",
    "URY": "乌拉圭",
    "AUS": "澳大利亚",
    "CAN": "加拿大",
    "EU": "欧盟",
    "GBR": "英国",
    "NZL": "新西兰",
    "CHN": "中国",
}

# OECD MEAT_CONSUMP 指标：BEEF_AND_VEAL 牛肉和小牛肉，KG_CAP 人均公斤
MEASURE = "KG_CAP"
COMMODITY = "BEEF_AND_VEAL"

# OECD SDMX REST API endpoint
# OECD 使用 .Stat Data Explorer 平台，SDMX 2.1 REST API
# Dataflow: OECD.AGR.OUTLOOK/MEAT_CONSUMP
# 实际的 SDMX API 在 sdmx.oecd.org 上
OECD_SDMX_URL = "https://sdmx.oecd.org/public/rest/data"


class OECDUnavailableError(RuntimeError):
    """OECD API 全部端点不可用时抛出。

    决策（2026-08-27 数据真实性红线修复）：
    硬编码 fallback 估算值**禁止**写入生产库（否则 2010-2024 历史段将
    以 is_forecast=0 伪装为实测，与 API 真值不可区分）。
    2026-08-27 政策收紧：fallback 代码路径已整体删除（硬编码估算数据函数
    与 demo 写库入口均已移除，连 demo 入口也不保留，避免将来误用）。
    API 失败时向上抛出此异常，由 OecdCollector._fetch_external 返回
    success=False + 明确 error_message，绝不生成估算数据。
    """


class OecdCollector(BaseCollector):
    """OECD MEAT_CONSUMP 数据采集器。

    从 OECD SDMX REST API 获取牛肉人均消费量数据（含历史+预测），
    写入 cattle_global.db 的 oecd_meat_consumption 表。
    """

    source_name: str = "oecd"
    source_type: DataSourceType = DataSourceType.API
    _update_frequency: str = "annual:3"

    _TABLES: list[str] = [
        "oecd_meat_consumption",
    ]

    @property
    def _source_db_path(self) -> str:
        """OECD 数据写入 cattle_global.db（统一 DB）。"""
        return str(settings.DB_PATHS.get(self.source_name, settings.DB_PATH_CATTLE_GLOBAL))

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:  # noqa: ARG002
        """从 OECD API 获取 MEAT_CONSUMP 数据并写入 DB。

        使用 aiohttp 直接调用 OECD SDMX REST API。
        全量覆盖写入 oecd_meat_consumption 表。

        数据真实性红线（2026-08-27）：
        - 仅真实 API 数据写入生产库（source='OECD_SDMX'）；
        - API 不可用时返回 success=False + error_message="OECD API 不可用，未写入任何数据"，
          绝不把硬编码估算值写库冒充实测（fallback 代码路径已整体删除）。

        Args:
            full_refresh: 是否全量刷新（OECD 数据始终全量拉取）

        Returns:
            FetchResult
        """
        try:
            rows_written = await _fetch_oecd_meat_consumption(self._source_db_path)
            return FetchResult(
                source_name=self.source_name,
                table_name="oecd_meat_consumption",
                rows_inserted=rows_written,
                success=True,
            )
        except OECDUnavailableError as e:
            logger.warning("OECD API unavailable: %s", e)
            return FetchResult(
                source_name=self.source_name,
                table_name="oecd_meat_consumption",
                rows_inserted=0,
                rows_errors=1,
                success=False,
                error_message=str(e),
                exception_type=type(e).__name__,
                upstream_url=OECD_SDMX_URL,
            )
        except Exception as e:
            logger.exception("OECD MEAT_CONSUMP fetch failed: %s", e)
            return self._error_result(e, url=OECD_SDMX_URL, table_name="oecd_meat_consumption")


async def _fetch_oecd_meat_consumption(db_path: str) -> int:
    """从 OECD SDMX REST API 获取 MEAT_CONSUMP 数据并写入 DB。

    使用 aiohttp 直接请求 OECD SDMX JSON REST API。
    全量覆盖写入 oecd_meat_consumption 表。

    OECD SDMX API 格式：
    /public/rest/data/{agency}.{dataset},{dataflow}/{dimensions}?format=jsondata

    Args:
        db_path: 目标 SQLite 数据库路径

    Returns:
        写入行数
    """
    logger.info("Fetching OECD MEAT_CONSUMP data via SDMX REST API...")

    # OECD SDMX REST API 数据查询
    # Agency: OECD, Dataset: AGR.OUTLOOK, Dataflow: DF_MEAT_CONSUMP
    # Dimensions: FREQ.A.LOCATION.COMMODITY.MEASURE.TIME_PERIOD
    # We want: .A.{country}.BEEF_AND_VEAL.KG_CAP.?
    #
    # OECD SDMX 2.1 REST 格式:
    # /data/{agency},{flow}/{key}/{provider}?format=jsondata

    # 构建国家列表
    country_codes = "+".join(TARGET_COUNTRIES.keys())

    # OECD SDMX REST URL
    # 尝试多种可能的 API 路径
    urls_to_try = [
        # SDMX 2.1 REST API with full agency.dataflow path
        (
            f"{OECD_SDMX_URL}/OECD.AGR.OUTLOOK,DF_MEAT_CONSUMP/"
            f"A.{country_codes}.{COMMODITY}.{MEASURE}"
            f"?startPeriod=1990&endPeriod=2035&format=jsondata"
        ),
        # Alternative: without frequency dimension
        (
            f"{OECD_SDMX_URL}/OECD.AGR.OUTLOOK,DF_MEAT_CONSUMP/"
            f".{country_codes}.{COMMODITY}.{MEASURE}"
            f"?startPeriod=1990&endPeriod=2035&format=jsondata"
        ),
        # SDMX-JSON via stats.oecd.org (legacy)
        (
            f"https://stats.oecd.org/sdmx-json/data/MEAT_CONSUMP/"
            f"{country_codes}.{COMMODITY}.{MEASURE}/all"
            f"?startTime=1990&endTime=2035"
        ),
    ]

    timeout = aiohttp.ClientTimeout(total=60)
    rows: list[tuple] = []

    async with aiohttp.ClientSession(timeout=timeout) as session:
        data_fetched = False
        for url in urls_to_try:
            try:
                logger.info("OECD: trying %s", url[:120])
                async with session.get(url) as resp:
                    if resp.status != 200:
                        logger.debug("OECD: HTTP %d for %s", resp.status, url[:80])
                        continue

                    content_type = resp.headers.get("Content-Type", "")
                    if "json" not in content_type:
                        logger.debug("OECD: non-JSON response (%s)", content_type)
                        continue

                    data = await resp.json()
                    rows = _parse_oecd_sdmx_json(data)
                    if rows:
                        logger.info("OECD: successfully parsed %d rows from API", len(rows))
                        data_fetched = True
                        break

            except aiohttp.ClientError as exc:
                logger.debug("OECD: HTTP error: %s", exc)
                continue
            except Exception as exc:
                logger.debug("OECD: parse error: %s", exc)
                continue

    if not data_fetched:
        logger.warning(
            "OECD MEAT_CONSUMP: all API endpoints failed. "
            "The OECD SDMX API may have changed. Consider updating the endpoint URLs."
        )
        # 数据真实性红线（2026-08-27）：API 全部失败时**绝不**生成估算数据。
        # 2026-08-27 政策收紧：fallback 代码路径（硬编码估算数据函数与 demo
        # 写库入口）已整体删除，连 demo 入口也不保留。
        # 正常采集路径抛异常 → _fetch_external 返回 success=False + error_message。
        raise OECDUnavailableError("OECD API 不可用，未写入任何数据")

    if not rows:
        logger.warning("No matching OECD MEAT_CONSUMP records found after filtering")
        return 0

    # 写入 DB（全量覆盖）—— 仅真实 API 数据到达此处
    return _write_to_db(db_path, rows, source="OECD_SDMX")


def _parse_oecd_sdmx_json(data: dict) -> list[tuple]:
    """解析 OECD SDMX-JSON 格式数据。

    SDMX-JSON 格式:
    {
        "dataSets": [{
            "series": {
                "0:0:0:0": {
                    "observations": {
                        "0": [value1, ...],
                        "1": [value2, ...],
                    }
                }
            }
        }],
        "structure": {
            "dimensions": {
                "series": [
                    {"id": "LOCATION", "values": [{"id": "USA"}, ...]},
                    ...
                ],
                "observation": [
                    {"id": "TIME_PERIOD", "values": [{"id": "1990"}, ...]},
                ]
            }
        }
    }
    """
    rows: list[tuple] = []

    try:
        data_sets = data.get("dataSets", [data])
        if not isinstance(data_sets, list):
            data_sets = [data_sets]

        structure = data.get("structure", {})

        # 解析维度信息
        dims_series = structure.get("dimensions", {}).get("series", [])
        dims_obs = structure.get("dimensions", {}).get("observation", [])

        # 找到 LOCATION, COMMODITY, MEASURE 维度的索引
        location_idx = -1
        _commodity_idx = -1
        _measure_idx = -1
        for i, dim in enumerate(dims_series):
            dim_id = dim.get("id", "")
            if dim_id == "LOCATION" or dim_id == "REF_AREA":
                location_idx = i
            elif dim_id == "COMMODITY":
                _commodity_idx = i
            elif dim_id == "MEASURE":
                _measure_idx = i

        # 获取 LOCATION 值列表
        locations = []
        if location_idx >= 0 and location_idx < len(dims_series):
            locations = [v.get("id", "") for v in dims_series[location_idx].get("values", [])]

        # 获取 TIME_PERIOD 值列表
        time_periods = []
        for dim in dims_obs:
            if dim.get("id", "") == "TIME_PERIOD":
                time_periods = [v.get("id", "") for v in dim.get("values", [])]
                break

        for ds in data_sets:
            series_data = ds.get("series", {})
            if not isinstance(series_data, dict):
                continue

            for series_key, series_val in series_data.items():
                # 解析 series key（格式: "loc_idx:comm_idx:meas_idx"）
                key_parts = series_key.split(":")
                if location_idx >= 0 and location_idx < len(key_parts):
                    loc_idx = int(key_parts[location_idx])
                    country_code = locations[loc_idx] if loc_idx < len(locations) else ""
                else:
                    country_code = ""

                if country_code not in TARGET_COUNTRIES:
                    continue

                observations = series_val.get("observations", {})
                if not isinstance(observations, dict):
                    continue

                country_name = TARGET_COUNTRIES[country_code]

                for obs_key, obs_val in observations.items():
                    # obs_key 是时间索引
                    try:
                        obs_idx = int(obs_key)
                    except (ValueError, TypeError):
                        continue

                    if obs_idx >= len(time_periods):
                        continue

                    year_str = time_periods[obs_idx]
                    try:
                        year_int = int(year_str)
                    except (ValueError, TypeError):
                        continue

                    # obs_val 是 [value, ...]
                    value = None
                    if isinstance(obs_val, list) and len(obs_val) > 0:
                        value = obs_val[0]
                    elif isinstance(obs_val, (int, float)):
                        value = obs_val

                    if value is None:
                        continue

                    try:
                        value_f = float(value)
                    except (ValueError, TypeError):
                        continue

                    from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import (
                        FORECAST_START_YEAR,
                    )

                    is_forecast = 1 if year_int >= FORECAST_START_YEAR else 0

                    now = datetime.now(timezone.utc).isoformat()
                    rows.append((country_code, country_name, year_int, value_f, is_forecast, now, now))

    except Exception as exc:
        logger.warning("OECD SDMX-JSON parse error: %s", exc)
        return []

    return rows


def _write_to_db(db_path: str, rows: list[tuple], source: str | None = None) -> int:
    """将 OECD 数据写入 SQLite 数据库（全量覆盖模式）。

    数据真实性红线（2026-08-27）：
    - 仅真实 API 数据调用本函数（source='OECD_SDMX'）；
    - 2026-08-27 政策收紧：fallback 写入入口（demo 写库函数）已整体删除，
      不存在任何估算数据写库路径。

    先确保表存在（含 source 列迁移），然后先删后插（全量覆盖）。

    Args:
        db_path: 目标 SQLite 数据库路径
        rows: 数据行列表 [(country_code, country_name, year, value, is_forecast, created_at, updated_at), ...]
        source: 数据来源标记（如 'OECD_SDMX'），写入 source 列；None 时 source 列置 NULL

    Returns:
        写入行数
    """
    conn = sqlite3.connect(db_path, timeout=30)
    conn.execute("PRAGMA journal_mode = WAL")

    try:
        # 确保表存在
        conn.execute("""
            CREATE TABLE IF NOT EXISTS oecd_meat_consumption (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                country_code TEXT NOT NULL,
                country_name TEXT NOT NULL,
                year INTEGER NOT NULL,
                value REAL NOT NULL,
                is_forecast INTEGER NOT NULL DEFAULT 0,
                source TEXT,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
        """)

        # 存量表迁移：旧表无 source 列 → 幂等补列
        _cols = {r[1] for r in conn.execute("PRAGMA table_info(oecd_meat_consumption)")}
        if "source" not in _cols:
            conn.execute("ALTER TABLE oecd_meat_consumption ADD COLUMN source TEXT")

        # 确保唯一索引存在
        conn.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS idx_oecd_meat_country_year
            ON oecd_meat_consumption(country_code, year)
        """)

        # 全量覆盖：先清空旧数据（真实 API 数据全量刷新语义）
        conn.execute("DELETE FROM oecd_meat_consumption")

        # 批量插入（带 source 标记）
        _rows = [(*r, source) for r in rows]
        conn.executemany(
            """
            INSERT INTO oecd_meat_consumption
                (country_code, country_name, year, value, is_forecast, created_at, updated_at, source)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            _rows,
        )

        conn.commit()
        count = conn.execute("SELECT COUNT(*) FROM oecd_meat_consumption").fetchone()[0]
        logger.info("OECD MEAT_CONSUMP: wrote %d rows to oecd_meat_consumption (source=%s)", count, source)
        return count

    finally:
        conn.close()
