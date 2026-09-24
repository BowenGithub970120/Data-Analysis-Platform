"""
factor_engine — 因子引擎模块
=============================

纯计算引擎，零 Web 依赖，纯 pandas/numpy 实现。

职责边界（vs easyxt_core/alpha_factors）：
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  factor_engine（本模块）：
    - 因子**构建**：用户通过公式/类模式自定义因子
    - 因子**分析**：IC 分析、分组回测、多空回测、IC 衰减、正交化
    - 因子**预处理**：极值处理、标准化、中性化
    - 因子**算子库**：86 个基础/应用/技术算子，供公式引擎调用
    - 因子**持久化**：ORM 模型（FactorDefinition / FactorAnalysisResult）

模块:
- operators/   : 86 算子库 (Level0 核心 / Level1 应用 / Level2 技术指标)
- analysis/    : 因子分析引擎 (IC/分组回测/多空/IC衰减/IC自相关/正交化)
- preprocess/  : 因子预处理管线 (极值/标准化/中性化)
- generate/    : 因子生成框架 (公式模式/类模式/AST安全沙箱)
- models/      : ORM 数据模型 (FactorDefinition / FactorAnalysisResult) — 需 SQLAlchemy
"""

# ── 核心便捷导入（纯计算，无外部依赖）──────────────────────────
from backend.src.apps.strategies.infrastructure.factor_engine.analysis import FactorAnalyzer
from backend.src.apps.strategies.infrastructure.factor_engine.generate import (
    ASTSandboxError,
    FactorBase,
    FactorGenerator,
    FormulaEngine,
)
from backend.src.apps.strategies.infrastructure.factor_engine.operators.registry import FULL_REGISTRY, get_operator
from backend.src.apps.strategies.infrastructure.factor_engine.preprocess import PreprocessPipeline, quick_preprocess


# ── ORM 模型便捷导入（需 SQLAlchemy 运行时）──────────────────────
# 使用惰性导入，在纯计算场景（无 SQLAlchemy）下不会拖垮模块加载
def __getattr__(name: str):
    if name in ("FactorDefinition", "FactorAnalysisResult"):
        from backend.src.apps.strategies.infrastructure.factor_engine import models as _models

        return getattr(_models, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "FactorAnalyzer",
    "quick_preprocess",
    "PreprocessPipeline",
    "FactorGenerator",
    "FactorBase",
    "FormulaEngine",
    "ASTSandboxError",
    "FactorDefinition",
    "FactorAnalysisResult",
    "FULL_REGISTRY",
    "get_operator",
]
