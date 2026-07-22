"""API 层：FastAPI 路由、请求/响应 Schema。

对外暴露 RESTful 接口。

导出：
- router: FastAPI APIRouter（由 controllers.py include_router 注册）
- schemas: 请求/响应 Pydantic DTO

CP2 新增（架构 §4.2 + 7.1，已合并至 sample_data.py）：
- sample_usa_nass_router: 🇺🇸 美国 NASS 大表采样
- sample_europe_meat_router: 🇪🇺 欧盟肉类产量采样
- sample_australia_mla_router: 🇦🇺 澳大利亚 MLA 交易市场采样
- sample_uruguay_dressing_router: 🇺🇾 乌拉圭周度出肉率采样

2026-07 重构（全球供需 balance 路由）：
- china_beef_router: 🇨🇳 中国 4 段公式表（从 /global/china/* 迁移至 /china/*）
- balance_sheet_router: 🌍 11 国供需平衡表（USDA PS&D 原始数据）

T03 新增：
- cold_storage_router: 🧊 USDA NASS 冻肉库存
"""

from backend.src.apps.crawler.cattle_global.api.balance_sheet import (
    router as balance_sheet_router,
)
from backend.src.apps.crawler.cattle_global.api.balance_sheet_admin import (
    router as balance_sheet_admin_router,
)
from backend.src.apps.crawler.cattle_global.api.china_beef import (
    router as china_beef_router,
)
from backend.src.apps.crawler.cattle_global.api.climate_extra import (
    router as climate_extra_router,
)
from backend.src.apps.crawler.cattle_global.api.cold_storage import (
    router as cold_storage_router,
)
from backend.src.apps.crawler.cattle_global.api.cost_benefit import (
    router as cost_benefit_router,
)
from backend.src.apps.crawler.cattle_global.api.ers_feed_grains import (
    router as ers_feed_grains_router,
)
from backend.src.apps.crawler.cattle_global.api.ers_livestock_outlook import (
    router as ers_livestock_outlook_router,
)
from backend.src.apps.crawler.cattle_global.api.mars_market import (
    router as mars_market_router,
)
from backend.src.apps.crawler.cattle_global.api.nass_cattle_inventory import (
    router as nass_cattle_inventory_router,
)
from backend.src.apps.crawler.cattle_global.api.router import router
from backend.src.apps.crawler.cattle_global.api.sample_data import (
    australia_router as sample_australia_mla_router,
)
from backend.src.apps.crawler.cattle_global.api.sample_data import (
    europe_router as sample_europe_meat_router,
)
from backend.src.apps.crawler.cattle_global.api.sample_data import (
    uruguay_router as sample_uruguay_dressing_router,
)
from backend.src.apps.crawler.cattle_global.api.sample_data import (
    usa_router as sample_usa_nass_router,
)
from backend.src.apps.crawler.cattle_global.api.us_drought import (
    router as us_drought_router,
)
from backend.src.apps.crawler.cattle_global.api.usda_market_price import (
    router as usda_market_price_router,
)

# T03: Shipping 路由（挂载在 cattle_global /shipping 前缀下）
from backend.src.apps.crawler.cattle_global.shipping.api import router as shipping_router

__all__ = [
    "router",
    "balance_sheet_router",
    "balance_sheet_admin_router",
    "china_beef_router",
    "climate_extra_router",
    "cold_storage_router",
    "cost_benefit_router",
    "ers_feed_grains_router",
    "ers_livestock_outlook_router",
    "mars_market_router",
    "nass_cattle_inventory_router",
    "sample_usa_nass_router",
    "sample_europe_meat_router",
    "sample_australia_mla_router",
    "sample_uruguay_dressing_router",
    "us_drought_router",
    "usda_market_price_router",
    "shipping_router",
]
