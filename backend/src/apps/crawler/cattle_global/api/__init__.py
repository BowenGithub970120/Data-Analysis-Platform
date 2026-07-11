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

2026-07-11 新增（全球供需 balance 路由，骨架版）：
- global_balance_router: 🌍 7 国供需平衡表 + 中国 4 段公式表
  - USDA PS&D 部分为骨架，USDA PSD Online API 待接入
  - 中国公式引擎已从 C:\\Users\\Scarcity\\Desktop\\projects\\ 迁移
"""

from backend.src.apps.crawler.cattle_global.api.global_balance import (
    router as global_balance_router,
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

__all__ = [
    "router",
    "global_balance_router",
    "sample_usa_nass_router",
    "sample_europe_meat_router",
    "sample_australia_mla_router",
    "sample_uruguay_dressing_router",
]
