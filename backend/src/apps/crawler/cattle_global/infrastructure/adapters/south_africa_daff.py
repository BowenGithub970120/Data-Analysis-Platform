"""南非 DAFF 数据下载适配器。

数据来源：
- 主: DAFF (Department of Agriculture, Forestry and Fisheries) https://www.daff.gov.za/
- 降级: UN Comtrade

写入 cattle_south_africa.db。

重构（审计 #9）：统一流程已抽取至 shared/country_adapter_base.BaseCountryAdapter。
南非独有逻辑：旧库 exports 曾用 value_zar 列（实为 Comtrade USD 误标），统一迁移为
value_usd —— 通过 `SouthAfricaAdapter._post_schema_setup` 覆写默认 no-op 钩子承载，
时机为 DDL commit 之后、24h 增量跳过检查之前（与原适配器一致）。本模块其余部分仅保留
schema（DDL）+ CountryAdapterConfig 配置 + 顶层瘦包装函数。行为与原实现逐字节等价。
"""

from __future__ import annotations

import logging
import os as _os
from pathlib import Path

import aiohttp
import sqlite3

from backend.src.apps.crawler.cattle_global.infrastructure.shared.country_adapter_base import (
    BaseCountryAdapter,
    CountryAdapterConfig,
)

logger = logging.getLogger(__name__)

_SA_SLAUGHTER_DDL: str = """
CREATE TABLE IF NOT EXISTS south_africa_slaughter (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    province TEXT NOT NULL DEFAULT '',
    species TEXT NOT NULL DEFAULT 'Cattle',
    category TEXT NOT NULL DEFAULT '',
    head_count INTEGER DEFAULT 0,
    carcass_weight_kg REAL,
    source TEXT NOT NULL DEFAULT 'FAOSTAT',
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, province, species, category, source)
)
"""

_SA_EXPORTS_DDL: str = """
CREATE TABLE IF NOT EXISTS south_africa_exports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    destination TEXT NOT NULL,
    product TEXT NOT NULL DEFAULT 'Beef',
    value_usd REAL,
    quantity_kg REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, destination, product)
)
"""

_CONFIG = CountryAdapterConfig(
    module_name="south_africa_daff",
    log_module_prefix="South Africa DAFF",
    country_name="South Africa",
    source_label="DAFF",
    slaughter_ddl=_SA_SLAUGHTER_DDL,
    exports_ddl=_SA_EXPORTS_DDL,
    slaughter_table="south_africa_slaughter",
    exports_table="south_africa_exports",
    geo_column="province",
    env_url_var="SA_DAFF_DATA_URL",
    candidate_urls=[
        "https://www.daff.gov.za/daffweb3/Branches/Agricultural-Production-Health-Food-Safety/Abattoirs",
        "https://www.statssa.gov.za/",
    ],
    reporter_m49=710,
    fallback_message="本土源(DAFF)暂无可解析数据 + Comtrade 无记录（如实 0 行，不臆造）",
)


class SouthAfricaAdapter(BaseCountryAdapter):
    """南非 DAFF 适配器：在共享模板基础上，DDL 之后完成历史 value_zar→value_usd 列迁移。"""

    def _post_schema_setup(self, conn: sqlite3.Connection) -> None:
        """将旧库 exports 的 value_zar 列（实为 Comtrade USD 误标）统一重命名为 value_usd。

        时机：DDL 创建并 commit 之后、24h 增量跳过检查之前（与原 SA 适配器完全一致）。
        仅当 value_zar 存在且 value_usd 尚不存在时才执行，幂等。
        """
        try:
            cols = [r[1] for r in conn.execute(f"PRAGMA table_info({self.config.exports_table})").fetchall()]
            if "value_zar" in cols and "value_usd" not in cols:
                conn.execute(f"ALTER TABLE {self.config.exports_table} RENAME COLUMN value_zar TO value_usd")
                conn.commit()
                self.logger.info("SA exports: renamed value_zar -> value_usd")
        except Exception as exc:  # noqa: BLE001
            self.logger.debug("SA exports migration skipped: %s", exc)


_ADAPTER = SouthAfricaAdapter(_CONFIG, logger=logging.getLogger(__name__))


async def fetch_south_africa(source_db_path: str, full_refresh: bool = False) -> dict[str, int]:
    """从南非公开数据源拉取牛产业数据（委托共享基类，行为与原实现等价）。"""
    return await _ADAPTER.fetch(source_db_path, full_refresh)


# UN Comtrade 辅助逻辑已迁移至 infrastructure/shared/comtrade_exports.py
# （exports 表改从 cattle_comtrade.db.comtrade_trade_by_partner 投影，避免重复打 API）
