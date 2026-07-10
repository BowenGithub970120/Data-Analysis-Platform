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
"""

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
    "sample_usa_nass_router",
    "sample_europe_meat_router",
    "sample_australia_mla_router",
    "sample_uruguay_dressing_router",
]
