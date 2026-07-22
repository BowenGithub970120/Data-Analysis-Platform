"""API 层：海运运价 FastAPI 路由与 Schema。

对外暴露 RESTful 接口（挂载于 cattle_global /shipping 前缀）。

导出：
- router: FastAPI APIRouter
- schemas: 请求/响应 Pydantic DTO
"""

from backend.src.apps.crawler.cattle_global.shipping.api.excel_upload import excel_router
from backend.src.apps.crawler.cattle_global.shipping.api.router import router

__all__ = [
    "router",
    "excel_router",
]
