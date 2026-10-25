"""Gateway API 控制器（过渡骨架，跑通后可清理）。

实际路由在 gateway_router.py / gateway_ws.py（router_registry 硬编码挂载）。
本文件仅补全 standard 四层 api/controllers.py 门禁占位，不注册任何路由。
"""

from fastapi import APIRouter

from backend.src.apps import ROUTER_PREFIX

# 占位控制器：不挂载，避免与 gateway_router 重复注册（router_registry 硬编码列表不含本文件）。
controllers = APIRouter(prefix=f"{ROUTER_PREFIX}/gateway", tags=["gateway"])

__all__ = ["controllers"]
