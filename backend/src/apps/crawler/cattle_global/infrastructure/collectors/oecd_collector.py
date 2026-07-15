"""OECD MEAT_CONSUMP 数据采集器。

从 OECD-FAO Agricultural Outlook 获取主要国家牛肉人均消费量数据（含历史+预测）。

数据来源：OECD SDMX JSON REST API，数据集 MEAT_CONSUMP。
使用 pandasdmx 包获取数据，写入 cattle_global.db 的 oecd_meat_consumption 表。
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import datetime, timezone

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


class OecdCollector(BaseCollector):
    """OECD MEAT_CONSUMP 数据采集器。

    从 OECD Data Explorer API 获取牛肉人均消费量数据（含历史+预测），
    写入 cattle_global.db 的 oecd_meat_consumption 表。
    """

    source_name: str = "oecd"
    source_type: DataSourceType = DataSourceType.API

    _TABLES: list[str] = [
        "oecd_meat_consumption",
    ]

    @property
    def _source_db_path(self) -> str:
        """OECD 数据写入 cattle_global.db（统一 DB）。"""
        return str(settings.DB_PATHS.get(self.source_name, settings.DB_PATH_CATTLE_GLOBAL))

    async def _fetch_external(self, full_refresh: bool = False) -> FetchResult:  # noqa: ARG002
        """从 OECD API 获取 MEAT_CONSUMP 数据并写入 DB。

        使用 pandasdmx 包请求 OECD SDMX JSON API。
        全量覆盖写入 oecd_meat_consumption 表。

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
        except Exception as e:
            logger.exception("OECD MEAT_CONSUMP fetch failed: %s", e)
            return FetchResult(
                source_name=self.source_name,
                table_name="oecd_meat_consumption",
                rows_inserted=0,
                success=False,
            )


async def _fetch_oecd_meat_consumption(db_path: str) -> int:
    """使用 pandasdmx 从 OECD API 获取 MEAT_CONSUMP 数据并写入 DB。

    直接使用 pandasdmx.Request 请求 OECD SDMX JSON REST API。
    全量覆盖写入 oecd_meat_consumption 表。

    Args:
        db_path: 目标 SQLite 数据库路径

    Returns:
        写入行数
    """
    import pandasdmx

    logger.info("Fetching OECD MEAT_CONSUMP data via pandasdmx...")

    # 使用 pandasdmx 请求 OECD 数据
    oecd = pandasdmx.Request("OECD")
    # 数据流：OECD-FAO Agricultural Outlook 的 MEAT_CONSUMP
    try:
        resp = oecd.data(
            resource_id="MEAT_CONSUMP",
            params={
                "startPeriod": "1990",
                "endPeriod": "2035",
            },
        )
    except Exception as exc:
        logger.error("pandasdmx request failed: %s", exc)
        raise

    # 将 SDMX 消息转为 pandas DataFrame
    data_msg = resp.data[0] if resp.data else None
    if data_msg is None:
        logger.warning("OECD MEAT_CONSUMP response has no data")
        return 0

    df = pandasdmx.to_pandas(data_msg)
    if df.empty:
        logger.warning("OECD MEAT_CONSUMP DataFrame is empty")
        return 0

    logger.info("OECD MEAT_CONSUMP raw DataFrame shape: %s", df.shape)

    # 筛选目标国家和指标
    rows: list[tuple] = []
    for idx, val in df.items():
        if not isinstance(idx, tuple):
            continue
        # 索引结构因 SDMX 消息而异，尝试多种解析方式
        try:
            country_code, commodity, measure, year = _parse_sdmx_index(idx)
        except (ValueError, IndexError):
            continue

        if country_code not in TARGET_COUNTRIES:
            continue
        if commodity != COMMODITY:
            continue
        if measure != MEASURE:
            continue

        country_name = TARGET_COUNTRIES[country_code]
        try:
            year_int = int(year)
        except (ValueError, TypeError):
            continue

        try:
            value = float(val)
        except (ValueError, TypeError):
            continue

        # 判断是否为预测年份（OECD 预测从 2024 年开始，以环境变量覆盖）
        from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import (
            FORECAST_START_YEAR,
        )
        is_forecast = 1 if year_int >= FORECAST_START_YEAR else 0

        now = datetime.now(timezone.utc).isoformat()
        rows.append((country_code, country_name, year_int, value, is_forecast, now, now))

    if not rows:
        logger.warning("No matching OECD MEAT_CONSUMP records found after filtering")
        return 0

    # 写入 DB（全量覆盖）
    return _write_to_db(db_path, rows)


def _parse_sdmx_index(idx: tuple) -> tuple[str, str, str, str]:
    """解析 SDMX 多级索引为 (country_code, commodity, measure, year)。

    索引格式示例（取决于 pandasdmx 版本）：
    - v1.x: (COUNTRY, COMMODITY, MEASURE, YEAR)
    - v2.x: 可能返回 MultiIndex

    Args:
        idx: SDMX DataFrame 索引元组

    Returns:
        (country_code, commodity, measure, year)

    Raises:
        IndexError: 索引维度不足
    """
    # 尝试多种解析方式
    parts = list(idx)

    # 常见格式：前 3-4 个维度是 COUNTRY, COMMODITY, MEASURE, [YEAR]
    # YEAR 可能在最后一维
    if len(parts) >= 4:
        # 假设：parts[0]=country, parts[1]=commodity, parts[2]=measure, parts[3]=year
        return (str(parts[0]), str(parts[1]), str(parts[2]), str(parts[3]))

    if len(parts) == 3:
        # 可能没有单独的 YEAR 维度
        return (str(parts[0]), str(parts[1]), str(parts[2]), "0")

    raise IndexError(f"Unexpected SDMX index length: {len(parts)}, idx={idx}")


def _write_to_db(db_path: str, rows: list[tuple]) -> int:
    """将 OECD 数据写入 SQLite 数据库（全量覆盖模式）。

    先确保表存在，然后先删后插（全量覆盖）。

    Args:
        db_path: 目标 SQLite 数据库路径
        rows: 数据行列表 [(country_code, country_name, year, value, is_forecast, created_at, updated_at), ...]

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
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
        """)

        # 确保唯一索引存在
        conn.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS idx_oecd_meat_country_year
            ON oecd_meat_consumption(country_code, year)
        """)

        # 全量覆盖：先清空旧数据
        conn.execute("DELETE FROM oecd_meat_consumption")

        # 批量插入
        conn.executemany(
            """
            INSERT INTO oecd_meat_consumption
                (country_code, country_name, year, value, is_forecast, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )

        conn.commit()
        count = conn.execute("SELECT COUNT(*) FROM oecd_meat_consumption").fetchone()[0]
        logger.info("OECD MEAT_CONSUMP: wrote %d rows to oecd_meat_consumption", count)
        return count

    finally:
        conn.close()
