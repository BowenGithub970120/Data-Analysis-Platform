"""
backend.modules.live_trading — 实盘交易模块 (已迁移至 DDD)
============================================================

⚠️  DEPRECATED: 此模块已迁移至 backend.src.apps.trading.infrastructure.live_trading
    请更新 import 路径。旧路径将在后续版本移除。
"""

import warnings

warnings.warn(
    "backend.modules.live_trading is deprecated, use backend.src.apps.trading.infrastructure.live_trading",
    DeprecationWarning,
    stacklevel=2,
)

from backend.src.apps.trading.infrastructure.live_trading.base import BaseRestClient, LiveOrderResult, LiveTradingError
from backend.src.apps.trading.infrastructure.live_trading.execution import place_order_from_signal
from backend.src.apps.trading.infrastructure.live_trading.factory import (
    create_client,
    exchange_demo_mode_enabled,
    merge_root_exchange_config_overlay,
    query_fee_rate,
)
from backend.src.apps.trading.infrastructure.live_trading.records import normalize_strategy_symbol
from backend.src.apps.trading.infrastructure.live_trading.symbols import (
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
