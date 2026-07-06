"""API 层：FastAPI 路由、请求/响应 Schema。

对外暴露 RESTful 接口。

导出：
- router: FastAPI APIRouter（由 controllers.py include_router 注册）
- schemas: 请求/响应 Pydantic DTO
"""

from backend.src.apps.crawler.cattle_global.api.router import router

__all__ = ["router"]
