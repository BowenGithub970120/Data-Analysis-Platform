"""
行情洞察 API 路由（聚合入口 · 拆分自 1013 行 GiantFile）
======================================================
原 market_insight_router.py（1013 行）拆分为：

  _insight_helpers.py        — 共享辅助函数（训练锁、状态缓存、Pydantic 模型）
  core_data_router.py       — 数据源 / 模型 / 配置 / 因子分析查询（19 个端点）
  execution_state_router.py  — 训练执行 / 状态管理 / 用户状态持久化（9 个端点）

本文件仅负责组装：定义带 prefix 的主 router，include_router 子路由。
路由签名/路径/HTTP 方法/response schema 零变更，前端完全无感。
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends

from backend.src.apps.market_insight.api.routers.core_data_router import (  # noqa: F401
    router as _core_data_router,
)
from backend.src.apps.market_insight.api.routers.execution_state_router import (  # noqa: F401
    router as _execution_state_router,
)
from backend.src.apps.market_insight.application.service import (  # noqa: F401
    MarketInsightService,
    get_market_insight_service,
)
from backend.src.shared.core.auth import get_current_user

logger = logging.getLogger(__name__)

# 保留原 router 定义（prefix / tags / dependencies 零变更）
router = APIRouter(
    prefix="/api/market-insight",
    tags=["market-insight"],
    dependencies=[Depends(get_current_user)],
)

# 汇总子路由（子路由自身 APIRouter() 不带 prefix，完整路径由主路由 prefix + 子路由端点拼接）
router.include_router(_core_data_router)
router.include_router(_execution_state_router)
