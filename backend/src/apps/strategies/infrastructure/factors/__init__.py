"""
统一因子管理包
==============
所有因子（内置 / Alpha101 / Alpha191 / 用户自定义）统一存放在此目录下，
按子目录分类：

  backend/src/apps/strategies/infrastructure/factors/
  ├── builtin/       ← 内置因子（momentum_1d, volatility_20d 等）
  ├── alpha101/      ← Alpha101 因子实现（alpha001-alpha101）
  ├── alpha191/      ← Alpha191 因子实现（alpha102-alpha191）
  ├── custom/        ← 用户通过 Monaco 编辑器创建的因子
  └── registry.py    ← 统一注册表 + 自动发现

使用方式：
  from backend.src.apps.strategies.infrastructure.factors import get_unified_registry, compute_factor

  registry = get_unified_registry()
  catalog  = registry.get_catalog()      # 全量目录
  result   = registry.compute("momentum_1d", df)  # 计算因子
"""

from backend.src.apps.strategies.infrastructure.factors.registry import (
    UnifiedFactorRegistry,
    compute_factor,
    get_factor_catalog,
    get_unified_registry,
)

__all__ = [
    "UnifiedFactorRegistry",
    "get_unified_registry",
    "compute_factor",
    "get_factor_catalog",
]
