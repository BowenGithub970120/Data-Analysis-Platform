"""
策略版本控制兼容路由
====================

该路由仅作为 `/api/strategy-version/*` 的兼容入口保留，
实际逻辑统一委托给 `strategy_router.py` 中的版本管理实现。
后续前端应统一使用 `/api/strategy/{strategy_id}/versions*`。
"""

from fastapi import APIRouter, Depends

from backend.src.apps.strategies.api.strategy_router import router as strategy_router
from backend.src.shared.core.auth import get_current_user

router = APIRouter(prefix="/api/v1/strategy-version", tags=["策略版本控制（兼容）"])
strategy_version_protected_router = APIRouter(
    prefix="/api/v1/strategy-version", tags=["策略版本控制（兼容）"], dependencies=[Depends(get_current_user)]
)


@router.get("/health")
def health_check():
    return {"success": True, "message": "strategy version compatibility router ok"}


for route in strategy_router.routes:
    path = getattr(route, "path", "")
    if path == "/api/strategy/{strategy_id}/versions":
        strategy_version_protected_router.add_api_route(
            "/list",
            route.endpoint,
            methods=list(route.methods or []),
            response_model=getattr(route, "response_model", None),
            name="strategy_version_list_compat",
        )
        strategy_version_protected_router.add_api_route(
            "",
            route.endpoint,
            methods=list(route.methods or []),
            response_model=getattr(route, "response_model", None),
            name="strategy_version_save_compat",
        )
    elif path == "/api/strategy/{strategy_id}/versions/compare":
        strategy_version_protected_router.add_api_route(
            "/compare",
            route.endpoint,
            methods=list(route.methods or []),
            response_model=getattr(route, "response_model", None),
            name="strategy_version_compare_compat",
        )
    elif path == "/api/strategy/{strategy_id}/rollback":
        strategy_version_protected_router.add_api_route(
            "/rollback",
            route.endpoint,
            methods=list(route.methods or []),
            response_model=getattr(route, "response_model", None),
            name="strategy_version_rollback_compat",
        )
    elif path == "/api/strategy/{strategy_id}/versions/{version_id}/code":
        strategy_version_protected_router.add_api_route(
            "/{version_id}/code",
            route.endpoint,
            methods=list(route.methods or []),
            response_model=getattr(route, "response_model", None),
            name="strategy_version_code_compat",
        )
    elif path == "/api/strategy/{strategy_id}/versions/{version_id}":
        strategy_version_protected_router.add_api_route(
            "",
            route.endpoint,
            methods=list(route.methods or []),
            response_model=getattr(route, "response_model", None),
            name="strategy_version_delete_compat",
        )
