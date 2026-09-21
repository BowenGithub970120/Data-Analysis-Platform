"""数据资产聚合 API 控制器（过渡骨架，跑通后可清理）。

实际路由在 api/ 下既有路由文件（router_registry 硬编码挂载）。
本文件仅补全 standard 四层 api/controllers.py 门禁占位，不注册任何路由。
"""

from fastapi import APIRouter

# 占位控制器：不挂载，避免与既有路由重复注册。
controllers = APIRouter()

__all__ = ["controllers"]
