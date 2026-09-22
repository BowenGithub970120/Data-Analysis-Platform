"""
Backtrader 回测引擎
===================
提供完整的 Backtrader 回测功能。

Author: AI Assistant
"""

from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import (
    PerformanceAnalyzer,
    PerformanceMetrics,
    create_analyzer,
)
from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import (
    CSVDataFeed,
    EasyXTDataFeed,
    create_data_feed,
    create_multi_symbol_mock_feeds,
    get_available_indicators,
)
from backend.src.apps.backtest.infrastructure.backtrader_engine.engine import (
    BacktestResult,
    BacktraderEngine,
    run_backtest,
)
from backend.src.apps.backtest.infrastructure.backtrader_engine.strategies import (
    STRATEGY_REGISTRY,
    ATRBreakoutStrategy,
    BaseStrategy,
    BollingerBandStrategy,
    DonchianATRStrategy,
    MACrossStrategy,
    MomentumStrategy,
    RBreakerStrategy,
    RSIStrategy,
    RUMIStrategy,
    SMAHoldStrategy,
    get_strategy_class,
    get_strategy_list,
)
from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
    UserStrategyValidationError,
    compile_user_strategy,
)

__all__ = [
    # 引擎
    "BacktraderEngine",
    "BacktestResult",
    "run_backtest",
    # 策略
    "BaseStrategy",
    "MACrossStrategy",
    "BollingerBandStrategy",
    "RSIStrategy",
    "MomentumStrategy",
    "SMAHoldStrategy",
    "DonchianATRStrategy",
    "ATRBreakoutStrategy",
    "RUMIStrategy",
    "RBreakerStrategy",
    "STRATEGY_REGISTRY",
    "get_strategy_list",
    "get_strategy_class",
    # 数据源
    "EasyXTDataFeed",
    "CSVDataFeed",
    "create_data_feed",
    "create_multi_symbol_mock_feeds",
    "get_available_indicators",
    "compile_user_strategy",
    "UserStrategyValidationError",
    "PerformanceMetrics",
    "PerformanceAnalyzer",
    "create_analyzer",
]
