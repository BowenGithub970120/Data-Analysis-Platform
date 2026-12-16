"""
因子分析路由 — 高级分析端点（Phase 0/1/2 · 拆分自 551 行 GiantFile）
===================================================================
原 factor_router_advanced.py（551 行）拆分为：

  factor_analysis_core_router.py      — Phase 0 基础 + 批量扫描 + 实盘评估 + 统一入口（6 个端点）
  factor_analysis_advanced_router.py  — Phase 1/2 高级稳健性分析（6 个端点）

本文件仅负责组装：定义不带 prefix 的主 router，include_router 子路由。
路由签名/路径/HTTP 方法/response schema 零变更，factor_router.py 中
`include_router(advanced_router)` 的引用路径不变。
"""

import logging

from fastapi import APIRouter, Depends

from backend.src.apps.strategies.api.factor_analysis_advanced_router import (  # noqa: F401
    router as _advanced_router,
)
from backend.src.apps.strategies.api.factor_analysis_core_router import (  # noqa: F401
    router as _core_router,
)
from backend.src.shared.core.auth import get_current_user

logger = logging.getLogger(__name__)

# 保留原 router 定义（tags / dependencies 零变更，不带 prefix——由 factor_router.py 上级注入）
router = APIRouter(
    tags=["因子分析 — 高级分析"],
    dependencies=[Depends(get_current_user)],
)

# 汇总子路由（子路由自身 APIRouter() 不带 prefix，完整路径由 factor_router.py 的
# prefix="/api/factor" 拼接本 router 的端点得到 /api/factor/suitability 等）
router.include_router(_core_router)
router.include_router(_advanced_router)
