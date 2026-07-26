"""
easy_xt 数据子包（项目内嵌版）
=============================
从桌面独立包内嵌到项目，所有依赖自包含。

公开接口：
  - DataAPI      — 通用数据 API（直接调用 xtquant / TDX / Eastmoney）
  - FuturesData  — 期货数据（TDX / Eastmoney / akshare fallback）
  - OptionsData  — 期权数据（TDX / Eastmoney）
"""

__version__ = "1.0.0-local"

# ── 数据模块（相对导入，自包含）─────────────────────────────────────
from .futures_data import FuturesData
from .options_data import OptionsData

# DataAPI 直接导入（已从外部库内嵌到本包）
try:
    from .data_api import DataAPI
except ImportError:
    DataAPI = None

__all__ = ["DataAPI", "FuturesData", "OptionsData"]
