"""
因子分析 API 路由（聚合入口）
==============================
路由前缀: /api/v1/factor

所有子路由通过 include_router 聚合，本文件仅负责组装。
实际端点分散在以下子模块中:

  factor_router_tools.py     — 工具端点（catalog, status, registry, demo）
  factor_router_analysis.py  — 核心分析（tear-sheet, single, multi-factor, correlation, orthogonal）
  factor_router_editor.py    — 编辑器/导出（export, operators, definitions CRUD）
  factor_router_advanced.py  — 高级分析（Phase 0/1/2 + batch-scan + 统一入口）
  _factor_models.py          — 共享 Pydantic 模型
"""

import logging

from fastapi import APIRouter, Depends

from backend.src.apps import ROUTER_PREFIX
from backend.src.apps.strategies.api.factor_router_advanced import router as advanced_router
from backend.src.apps.strategies.api.factor_router_analysis import router as analysis_router
from backend.src.apps.strategies.api.factor_router_editor import router as editor_router
from backend.src.apps.strategies.api.factor_router_tools import router as tools_router
from backend.src.shared.core.auth import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix=f"{ROUTER_PREFIX}/factor",
    tags=["因子分析（factor_engine + Alphalens 引擎）"],
    dependencies=[Depends(get_current_user)],
)

# 按优先级聚合子路由（工具 → 核心 → 编辑器 → 高级）
router.include_router(tools_router)
router.include_router(analysis_router)
router.include_router(editor_router)
router.include_router(advanced_router)


# ═══════════════════════════════════════════════════════════════════════════════
# 向后兼容重导出（测试文件直接导入这些函数名）
# ═══════════════════════════════════════════════════════════════════════════════

from backend.src.apps.strategies.api.factor_router_editor import (  # noqa: E402, F401
    get_editing_rules,
    test_formula,
)
from backend.src.apps.strategies.infrastructure.factor.service import get_factor_service  # noqa: E402, F401
