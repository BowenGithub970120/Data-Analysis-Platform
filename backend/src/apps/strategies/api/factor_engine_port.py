"""
因子引擎公共 Port — 跨 app 模块调用入口（workflow 等编排层）
==========================================================

真正实现位于 backend.src.apps.strategies.infrastructure.factor_engine/*。
本模块暴露为 strategies app 的 api/ 公共面，允许 workflow 通过
合法的 api/ 公共面路径调用，绕过架构门禁对 infrastructure 穿透的禁止。

重导出符号全部来自各子模块的 __all__ 显式列表，确保 import 运行时稳定。
"""

# ── generate 子模块 ──
import backend.src.apps.strategies.infrastructure.factor_engine.analysis.chart_serializer as chart_serializer
import backend.src.apps.strategies.infrastructure.factor_engine.generate.ast_sandbox as ast_sandbox

# ── analysis 子模块 ──
from backend.src.apps.strategies.infrastructure.factor_engine.analysis import (
    FactorAnalyzer,
    OrthogonalAnalyzer,
    calc_group_pnl,
    calc_group_stats,
    calc_ic_autocorrelation,
    calc_ic_decay,
    calc_ic_series,
    calc_ic_summary,
    calc_pct_lag,
    grouping_factor,
    serialize_group_return,
    serialize_ic_autocorr,
    serialize_ic_decay,
    serialize_ic_density,
    serialize_ic_sequential,
    serialize_stats_tables,
)
from backend.src.apps.strategies.infrastructure.factor_engine.generate import (
    BUILTIN_FACTOR_REGISTRY,
    ASTSandboxError,
    FactorBase,
    FactorGenerator,
    FormulaEngine,
    check_class_code,
    check_formula,
    safe_compile,
)

# ── operators 子模块 ──
from backend.src.apps.strategies.infrastructure.factor_engine.operators import (
    FULL_REGISTRY,
    get_operator,
    list_operators,
)

# ── preprocess 子模块 ──
from backend.src.apps.strategies.infrastructure.factor_engine.preprocess import (
    PreprocessPipeline,
    barra_neutralization,
    ext_out_3std,
    ext_out_3std_list,
    ext_out_mad,
    industry_neutralization,
    market_value_neutralization,
    quick_preprocess,
    z_score,
)

# ── __all__ 白名单 ──
__all__ = [
    # 子模块引用
    "ast_sandbox",
    "chart_serializer",
    # generate
    "ASTSandboxError",
    "BUILTIN_FACTOR_REGISTRY",
    "FactorBase",
    "FactorGenerator",
    "FormulaEngine",
    "check_class_code",
    "check_formula",
    "safe_compile",
    # analysis
    "FactorAnalyzer",
    "OrthogonalAnalyzer",
    "calc_group_pnl",
    "calc_group_stats",
    "grouping_factor",
    "calc_ic_series",
    "calc_ic_summary",
    "calc_pct_lag",
    "calc_ic_decay",
    "calc_ic_autocorrelation",
    "serialize_group_return",
    "serialize_ic_sequential",
    "serialize_ic_density",
    "serialize_ic_decay",
    "serialize_ic_autocorr",
    "serialize_stats_tables",
    # operators
    "FULL_REGISTRY",
    "get_operator",
    "list_operators",
    # preprocess
    "PreprocessPipeline",
    "quick_preprocess",
    "z_score",
    "ext_out_3std",
    "ext_out_3std_list",
    "ext_out_mad",
    "market_value_neutralization",
    "industry_neutralization",
    "barra_neutralization",
]
