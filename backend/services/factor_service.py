"""
因子分析 Service 层
====================
从 factor_router.py 提取的核心业务逻辑，现已拆分为子模块。
本文件保留向后兼容的公开接口，所有实现委托给 backend.services.factor.* 子模块。

子模块结构:
  - factor/utils.py        — 工具函数 + 常量
  - factor/engine_adapter.py — 因子引擎适配 + 数据构建
  - factor/analysis.py     — 核心分析函数（单因子/正交化/多因子/相关性）
  - factor/combination.py  — 因子组合模型（适合性/载荷/评分）
  - factor/pdf_export.py   — PDF 导出
  - factor/executor.py     — 因子执行 + 同步 + 注册
  - factor/service.py      — FactorService 门面类 + 单例
"""

from __future__ import annotations

# ── 工具函数（向后兼容）───────────────────────────────────────────────────────
from backend.services.factor.utils import (
    FALLBACK_SH,
    FALLBACK_SZ,
    compute_quality_score,
    safe_float,
    score_to_grade,
)

# ── 模块级函数（向后兼容）─────────────────────────────────────────────────────
from backend.services.factor.analysis import (
    run_correlation_analysis,
    run_multi_factor_analysis,
    run_orthogonal_analysis,
    run_real_factor_series,
    run_single_tear_sheet,
)
from backend.services.factor.combination import (
    run_factor_loadings,
    run_factor_score,
    run_suitability_check,
)
from backend.services.factor.engine_adapter import (
    build_prices_and_factors,
    get_factor_engine_and_api,
)
from backend.services.factor.executor import (
    exec_python_factor,
    register_custom_factor,
    sync_factor_to_file,
)
from backend.services.factor.pdf_export import export_factor_pdf

# ── FactorService 类 + 单例 ──────────────────────────────────────────────────
from backend.services.factor.service import FactorService, get_factor_service

# ── 向后兼容别名 ─────────────────────────────────────────────────────────────
_safe_float = safe_float
_compute_quality_score = compute_quality_score
_score_to_grade = score_to_grade
_FALLBACK_SZ = FALLBACK_SZ
_FALLBACK_SH = FALLBACK_SH
_get_factor_engine_and_api = get_factor_engine_and_api
_build_prices_and_factors = build_prices_and_factors
_exec_python_factor = exec_python_factor
_sync_factor_to_file = sync_factor_to_file
_register_custom_factor = register_custom_factor
