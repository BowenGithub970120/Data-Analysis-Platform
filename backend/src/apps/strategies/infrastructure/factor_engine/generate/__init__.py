"""
factor_engine.generate — 因子生成子模块

提供公式引擎和因子构建器：
  - FormulaEngine: 字符串公式 → pd.Series（AST 安全沙箱保护）
  - FactorGenerator: 统一因子构建入口（公式/内置/类模式）
  - FactorBase: 类模式因子基类
  - ASTSandboxError: 公式安全违规异常

# 为什么需要 AST 沙箱？
# 因子公式是用户自由输入的字符串，直接 eval() 等于把服务器交给用户。
# AST 静态分析能在执行前拦截 import/属性访问/危险内置函数等，
# 只放行算术运算和已注册算子调用。这是"默认拒绝"策略——
# 未被白名单允许的操作一律拒绝，而非"默认允许+黑名单过滤"。
"""

from backend.src.apps.strategies.infrastructure.factor_engine.generate.ast_sandbox import (
    ASTSandboxError,
    check_class_code,
    check_formula,
    safe_compile,
)
from backend.src.apps.strategies.infrastructure.factor_engine.generate.factor_generator import (
    BUILTIN_FACTOR_REGISTRY,
    FactorBase,
    FactorGenerator,
)
from backend.src.apps.strategies.infrastructure.factor_engine.generate.formula_engine import FormulaEngine

__all__ = [
    "FormulaEngine",
    "FactorGenerator",
    "FactorBase",
    "ASTSandboxError",
    "check_formula",
    "check_class_code",
    "safe_compile",
    "BUILTIN_FACTOR_REGISTRY",
]
