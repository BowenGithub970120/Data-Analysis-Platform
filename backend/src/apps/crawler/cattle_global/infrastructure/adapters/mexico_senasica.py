"""墨西哥 SENASICA / SIAP 数据下载适配器。

数据来源：
- 主: SIAP (Servicio de Información Agroalimentaria y Pesquera) 公开数据
  - 屠宰量: https://www.gob.mx/siap/
  - 贸易数据: SAT/SIAP 公开统计
- 降级: UN Comtrade (牛肉贸易 HS 0201/0202)

写入 cattle_mexico.db 的表：
- mexico_slaughter: 屠宰量 (月/年×州×品类)
- mexico_exports: 牛肉出口 (月×目的国)

注意: 墨西哥政府数据主要通过 PDF/Excel 发布，无公开 REST API。
此适配器通过 UN Comtrade 获取贸易数据，屠宰数据依赖手动下载的公开统计。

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

# ━━ DDL（schema 是数据，留在各国文件最透明）━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_MEXICO_SLAUGHTER_DDL: str = """
CREATE TABLE IF NOT EXISTS mexico_slaughter (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT '',
    species TEXT NOT NULL DEFAULT 'Cattle',
    category TEXT NOT NULL DEFAULT '',
    head_count INTEGER DEFAULT 0,
    carcass_weight_kg REAL,
    unit TEXT NOT NULL DEFAULT 'HEAD',
    source TEXT NOT NULL DEFAULT 'FAOSTAT',
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, state, species, category, source)
)
"""

_MEXICO_EXPORTS_DDL: str = """
CREATE TABLE IF NOT EXISTS mexico_exports (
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
    module_name="mexico_senasica",
    log_module_prefix="Mexico SENASICA",
    country_name="Mexico",
    source_label="SIAP",
    slaughter_ddl=_MEXICO_SLAUGHTER_DDL,
    exports_ddl=_MEXICO_EXPORTS_DDL,
    slaughter_table="mexico_slaughter",
    exports_table="mexico_exports",
    geo_column="state",
    env_url_var="MEXICO_SIAP_DATA_URL",
    candidate_urls=[
        "https://www.gob.mx/siap/articulos/cierre-pecuario",
        "https://www.gob.mx/siap/articulos/produccion-pecuaria-bovinos",
    ],
    reporter_m49=484,
    fallback_message="本土源(SIAP)暂无可解析数据 + Comtrade 无记录（如实 0 行，不臆造）",
)

_ADAPTER = BaseCountryAdapter(_CONFIG, logger=logging.getLogger(__name__))


async def fetch_mexico(source_db_path: str, full_refresh: bool = False) -> dict[str, int]:
    """从墨西哥公开数据源拉取牛产业数据（委托共享基类，行为与原实现等价）。"""
    return await _ADAPTER.fetch(source_db_path, full_refresh)


# UN Comtrade 辅助逻辑已迁移至 infrastructure/shared/comtrade_exports.py
# （exports 表改从 cattle_comtrade.db.comtrade_trade_by_partner 投影，避免重复打 API）
