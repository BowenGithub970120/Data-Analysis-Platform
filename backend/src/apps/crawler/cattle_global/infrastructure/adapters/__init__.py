"""Cattle Global 数据获取适配器层。

每个数据源的 API/下载逻辑封装为独立 adapter，
通过 BaseCollector._fetch_external() 钩子调用。

已迁移数据源（18 个 adapter，OECD 已于 2026-07-10 移除）：
- brazil_secex         — 巴西 SECEX REST API (HS编码+年月切片)
- brazil_cepea         — 巴西 CEPEA 活牛价格 XLS
- eurostat_agri        — Eurostat 农业统计 (肉类产量/屠宰/牛奶)
- eurostat_comext      — Eurostat Comext 牛肉贸易 (DS-045409, HS6)
- eurostat_herds       — Eurostat 牛群/猪群存栏 (apro_mt_lscatl/lspig)
- australia_abs        — 澳大利亚 ABS SDMX API
- australia_mla        — 澳大利亚 MLA Statistics API (13 端点)
- comtrade_adapter     — UN Comtrade API v2 (基础版 2 国)
- argentina_magyp      — 阿根廷 MAGyP CKAN API (1 活跃数据源)
- argentina_ipcva      — 阿根廷 IPCVA Agrositio HTML 解析 (6 表)
- canada_adapter       — 加拿大 StatCan CSV ZIP 下载 (VPN代理)
- new_zealand_adapter  — 新西兰 Stats NZ SDMX API
- usa_adapter          — 美国 USDA ERS/NASS 下载 (需 API Key)
- uruguay_adapter      — 乌拉圭 INAC 爬虫 (Playwright)
- climate_adapter      — 全球气候/海洋指数 (18 表, 40+ 时序)
- remaining_sources    — FAO
- uk_ahdb              — 英国 AHDB Excel 下载+解析 (5 文件, 3 表)
- mars_adapter         — USDA AMS MARS API (6 Slug)
- nass_cold_storage_adapter — USDA NASS Cold Storage API

共享工具：
- shared/config.py     — API Key + VPN 代理配置

2026-07-11 清理：
- 删除 temp_file_manager.py（无 import，已备份到 .cleanup-backup-2026-07-10/10-dead-code/）
- 删除 shared/translate.py（无 import，已备份到 .cleanup-backup-2026-07-10/10-dead-code/）
"""

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.argentina_ipcva import fetch_argentina_ipcva
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.argentina_magyp import fetch_argentina_magyp
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.australia_abs import fetch_australia_abs
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.australia_mla import fetch_australia_mla
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.brazil_cepea import fetch_brazil_cepea
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.brazil_secex import fetch_brazil_secex
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.canada_adapter import fetch_canada
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.climate_adapter import fetch_climate
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.comtrade_adapter import fetch_comtrade
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.ers_feed_grains_adapter import fetch_ers_feed_grains
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.ers_livestock_outlook_adapter import (
    fetch_ers_livestock_outlook,
)
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.eurostat_agri import fetch_eurostat_agri
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.eurostat_comext import fetch_eurostat_comext
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.eurostat_herds import fetch_eurostat_herds
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import HttpClient
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.mars_adapter import fetch_mars
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.nass_cattle_inventory_adapter import (
    fetch_nass_cattle_inventory,
)
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.nass_cold_storage_adapter import fetch_cold_storage
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.new_zealand_adapter import fetch_new_zealand
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.remaining_sources import fetch_fao
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.uk_ahdb import fetch_uk_ahdb
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.uruguay_adapter import fetch_uruguay
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.us_drought_monitor_adapter import fetch_us_drought
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.usa_adapter import fetch_usa

__all__ = [
    "fetch_argentina_ipcva",
    "fetch_argentina_magyp",
    "fetch_australia_abs",
    "fetch_australia_mla",
    "fetch_brazil_cepea",
    "fetch_brazil_secex",
    "fetch_canada",
    "fetch_climate",
    "fetch_cold_storage",
    "fetch_comtrade",
    "fetch_ers_feed_grains",
    "fetch_ers_livestock_outlook",
    "fetch_eurostat_agri",
    "fetch_eurostat_comext",
    "fetch_eurostat_herds",
    "fetch_fao",
    "fetch_mars",
    "fetch_nass_cattle_inventory",
    "fetch_new_zealand",
    "fetch_uruguay",
    "fetch_uk_ahdb",
    "fetch_us_drought",
    "fetch_usa",
    "HttpClient",
]
