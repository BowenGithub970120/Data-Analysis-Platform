"""
factor_engine.models — 因子引擎数据模型

提供两个 ORM 模型：
  - FactorDefinition: 因子定义（公式/类代码），供保存复用
  - FactorAnalysisResult: 因子分析结果，供历史回溯对比
"""

from backend.src.apps.strategies.infrastructure.factor_engine.models.analysis_result import FactorAnalysisResult
from backend.src.apps.strategies.infrastructure.factor_engine.models.factor_definition import FactorDefinition

__all__ = [
    "FactorDefinition",
    "FactorAnalysisResult",
]
