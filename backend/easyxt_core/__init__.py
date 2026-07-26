"""
EasyXT 核心库 (已迁移至 DDD: market_data/infrastructure/easyxt/core)

本文件为向后兼容 shim，所有导入自动重定向到新位置。
"""

import warnings

warnings.warn(
    "backend.easyxt_core 已迁移至 backend.src.apps.market_data.infrastructure.easyxt.core，"
    "请更新导入路径。旧路径将在未来版本中移除。",
    DeprecationWarning,
    stacklevel=2,
)

from backend.src.apps.market_data.infrastructure.easyxt.core.api import EasyXT, EasyXTClient
from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI
from backend.src.apps.market_data.infrastructure.easyxt.core.dragon_tiger import DragonTigerData, get_dragon_tiger
from backend.src.apps.market_data.infrastructure.easyxt.core.exceptions import (
    EasyXTConnectionError,
    EasyXTDataError,
    EasyXTError,
    EasyXTTradeError,
)
from backend.src.apps.market_data.infrastructure.easyxt.core.money_flow import MoneyFlowData, get_money_flow
from backend.src.apps.market_data.infrastructure.easyxt.core.sector_data import SectorData, get_sector_data
from backend.src.apps.market_data.infrastructure.easyxt.core.trade_api import OrderSide, OrderType, TradeAPI
from backend.src.apps.market_data.infrastructure.easyxt.core.utils import (
    format_symbol,
    parse_period,
    safe_float,
    safe_int,
)

__version__ = "1.3.0"
__all__ = [
    "EasyXT",
    "EasyXTClient",
    "DataAPI",
    "TradeAPI",
    "OrderType",
    "OrderSide",
    "format_symbol",
    "parse_period",
    "safe_float",
    "safe_int",
    "EasyXTError",
    "EasyXTConnectionError",
    "EasyXTDataError",
    "EasyXTTradeError",
    "DragonTigerData",
    "get_dragon_tiger",
    "MoneyFlowData",
    "get_money_flow",
    "SectorData",
    "get_sector_data",
]
