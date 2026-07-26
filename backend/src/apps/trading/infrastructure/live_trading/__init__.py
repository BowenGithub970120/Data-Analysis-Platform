"""
backend.modules.live_trading — 实盘交易模块
=============================================

提供实盘交易的核心能力：
- BaseRestClient: 交易所 REST 客户端基类
- BinanceFuturesClient / BinanceSpotClient: Binance 客户端
- BitgetMixClient / BitgetSpotClient: Bitget 客户端
- create_client: 交易所客户端工厂函数
- place_order_from_signal: 信号→订单 转换与执行
- Symbol normalization helpers
"""

from .base import BaseRestClient, LiveOrderResult, LiveTradingError
from .execution import place_order_from_signal
from .factory import create_client, exchange_demo_mode_enabled, merge_root_exchange_config_overlay, query_fee_rate
from .records import normalize_strategy_symbol
from .symbols import (
    to_binance_futures_symbol,
    to_bitget_um_symbol,
)

__all__ = [
    "BaseRestClient",
    "LiveOrderResult",
    "LiveTradingError",
    "to_binance_futures_symbol",
    "to_bitget_um_symbol",
    "create_client",
    "exchange_demo_mode_enabled",
    "merge_root_exchange_config_overlay",
    "query_fee_rate",
    "place_order_from_signal",
    "normalize_strategy_symbol",
]
