"""
backend.modules.easyxt — 量化工具模块（统一入口）

合并三个子包：
- backend.easyxt_core → modules.easyxt.core
- backend.easyxt_backtest → modules.easyxt.backtest
- backend.easyxt_strategies → modules.easyxt.strategies

用法：
  from backend.modules.easyxt.core import ...
  from backend.modules.easyxt.backtest import ...
  from backend.modules.easyxt.strategies import ...
"""

import importlib


def __getattr__(name):
    """延迟加载子模块"""
    submodules = ["core", "backtest", "strategies"]
    if name in submodules:
        return importlib.import_module(f"backend.easyxt_{name}")
    raise AttributeError(f"module 'backend.modules.easyxt' has no attribute '{name}'")
