"""巴拉圭 SENACSA 数据下载适配器。

数据来源：
- 主: SENACSA (Servicio Nacional de Calidad y Salud Animal)
  - 公开统计: https://www.senacsa.gov.py/ (PDF/Excel 格式)
- 降级: UN Comtrade (牛肉贸易 HS 0201/0202)

写入 cattle_paraguay.db。

重构（审计 #9）：统一流程已抽取至 shared/country_adapter_base.BaseCountryAdapter，
本模块仅保留 schema（DDL，作为数据最透明地留在此处）+ CountryAdapterConfig 配置
+ 顶层瘦包装函数。行为与原实现逐字节等价。
"""

from __future__ import annotations

import logging
import os as _os
from pathlib import Path

import aiohttp

from backend.src.apps.crawler.cattle_global.infrastructure.shared.country_adapter_base import (
    BaseCountryAdapter,
    CountryAdapterConfig,
)

logger = logging.getLogger(__name__)

_PARAGUAY_SLAUGHTER_DDL: str = """
CREATE TABLE IF NOT EXISTS paraguay_slaughter (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    species TEXT NOT NULL DEFAULT 'Cattle',
    category TEXT NOT NULL DEFAULT '',
    head_count INTEGER DEFAULT 0,
    carcass_weight_kg REAL,
    source TEXT NOT NULL DEFAULT 'FAOSTAT',
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, species, category, source)
)
"""

_PARAGUAY_EXPORTS_DDL: str = """
CREATE TABLE IF NOT EXISTS paraguay_exports (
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
    module_name="paraguay_senacsa",
    log_module_prefix="Paraguay SENACSA",
    country_name="Paraguay",
    source_label="SENACSA",
    slaughter_ddl=_PARAGUAY_SLAUGHTER_DDL,
    exports_ddl=_PARAGUAY_EXPORTS_DDL,
    slaughter_table="paraguay_slaughter",
    exports_table="paraguay_exports",
    geo_column="",
    env_url_var="PARAGUAY_SENACSA_DATA_URL",
    candidate_urls=[
        "https://www.senacsa.gov.py/estadisticas",
        "https://www.senacsa.gov.py/sitio/index/estadisticas",
    ],
    reporter_m49=600,
    fallback_message="本土源(SENACSA)暂无可解析数据 + Comtrade 无记录（如实 0 行，不臆造）",
)

_ADAPTER = BaseCountryAdapter(_CONFIG, logger=logging.getLogger(__name__))


async def fetch_paraguay(source_db_path: str, full_refresh: bool = False) -> dict[str, int]:
    """从巴拉圭公开数据源拉取牛产业数据（委托共享基类，行为与原实现等价）。"""
    return await _ADAPTER.fetch(source_db_path, full_refresh)


# UN Comtrade 辅助逻辑已迁移至 infrastructure/shared/comtrade_exports.py
# （exports 表改从 cattle_comtrade.db.comtrade_trade_by_partner 投影，避免重复打 API）
