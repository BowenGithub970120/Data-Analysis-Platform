"""
Alphalens 因子分析引擎——薄代理（真实实现已迁 shared/core）
===========================================================

真实实现：``backend.src.shared.core.alphalens_engine``
（纯计算引擎，零 app 内部依赖，仅依赖 shared.core.paths + pandas/numpy/scipy）

本文件保留为 backtest app 内的向后兼容代理。
使用显式 re-export 而非 ``import *``，确保下划线前缀的内部函数也能透传。
"""

from backend.src.shared.core.alphalens_engine import (  # noqa: F401,F403
    BACKEND_DIR,
    FACTOR_CATALOG,
    # 公共类 / 常量
    AlphalensEngine,
    AlphalensError,
    # 下划线内部函数（backtest 内部模块 + 测试需要）
    _alpha001,
    _alpha002,
    _alpha003,
    _alpha004,
    _alpha005,
    _alpha006,
    _alpha007,
    _alpha008,
    _alpha009,
    _alpha010,
    _alphalens_available,
    _clean_alphalens_inputs,
    _normalize_dates,
    _prepare_factor_series,
    _prepare_prices_wide,
    _resolve_alphalens_dir,
    # 公共函数
    compute_builtin_factor,
    get_alphalens_engine,
    get_builtin_factor_catalog,
)
