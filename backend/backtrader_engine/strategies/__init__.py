"""Backtrader 策略包。"""

import logging

from .atr_breakout_strategy import ATRBreakoutStrategy
from .base import BaseStrategy
from .bollinger_band_strategy import BollingerBandStrategy
from .donchian_atr_strategy import DonchianATRStrategy
from .ma_cross_strategy import MACrossStrategy
from .momentum_strategy import MomentumStrategy
from .rbreaker_strategy import RBreakerStrategy
from .rsi_strategy import RSIStrategy
from .rumi_strategy import RUMIStrategy
from .sma_hold_strategy import SMAHoldStrategy

logger = logging.getLogger(__name__)

try:
    from .grid_strategy import GridStrategy
except ImportError:
    GridStrategy = None

STRATEGY_REGISTRY = {
    "MACross": {
        "class": MACrossStrategy,
        "name": "双均线策略",
        "description": "快速均线上穿慢速均线买入，下穿卖出；支持止损止盈",
        "params": [
            {"name": "fast_period", "label": "快线周期", "type": "int", "default": 5, "min": 2, "max": 50},
            {"name": "slow_period", "label": "慢线周期", "type": "int", "default": 20, "min": 5, "max": 200},
            {"name": "stop_loss", "label": "止损比例", "type": "float", "default": 0.08, "min": 0, "max": 0.5},
            {"name": "take_profit", "label": "止盈比例", "type": "float", "default": 0.15, "min": 0, "max": 1.0},
        ],
        "indicators": ["ma_fast", "ma_slow"],
    },
    "BollingerBand": {
        "class": BollingerBandStrategy,
        "name": "布林带策略",
        "description": "价格触及下轨买入，价格触及上轨卖出",
        "params": [
            {"name": "period", "label": "周期", "type": "int", "default": 20, "min": 5, "max": 100},
            {"name": "devfactor", "label": "标准差倍数", "type": "float", "default": 2.0, "min": 1.0, "max": 5.0},
        ],
        "indicators": ["boll_upper", "boll_mid", "boll_lower"],
    },
    "RSI": {
        "class": RSIStrategy,
        "name": "RSI 策略",
        "description": "RSI低于超卖阈值买入，高于超买阈值卖出",
        "params": [
            {"name": "period", "label": "周期", "type": "int", "default": 14, "min": 5, "max": 50},
            {"name": "oversold", "label": "超卖阈值", "type": "int", "default": 30, "min": 10, "max": 40},
            {"name": "overbought", "label": "超买阈值", "type": "int", "default": 70, "min": 60, "max": 90},
        ],
        "indicators": ["rsi"],
    },
    "Momentum": {
        "class": MomentumStrategy,
        "name": "动量策略",
        "description": "动量指标上穿零线买入，下穿零线卖出",
        "params": [
            {"name": "period", "label": "周期", "type": "int", "default": 10, "min": 3, "max": 50},
            {"name": "threshold", "label": "阈值", "type": "float", "default": 0, "min": -10, "max": 10},
        ],
        "indicators": ["momentum"],
    },
    "SMAHold": {
        "class": SMAHoldStrategy,
        "name": "均线持有策略",
        "description": "价格站上均线买入，持有固定K线后卖出",
        "params": [
            {"name": "period_value", "label": "均线周期", "type": "int", "default": 15, "min": 5, "max": 120},
            {"name": "hold_bars", "label": "持有K线数", "type": "int", "default": 5, "min": 1, "max": 60},
        ],
        "indicators": ["ma_fast"],
    },
    "DonchianATR": {
        "class": DonchianATRStrategy,
        "name": "唐奇安 ATR 策略",
        "description": "通道突破入场，结合 ATR 风险控制与加仓",
        "params": [
            {"name": "entry_period", "label": "入场周期", "type": "int", "default": 20, "min": 5, "max": 120},
            {"name": "exit_period", "label": "出场周期", "type": "int", "default": 10, "min": 2, "max": 60},
            {"name": "atr_period", "label": "ATR周期", "type": "int", "default": 14, "min": 5, "max": 60},
            {"name": "risk_pct", "label": "风险比例", "type": "float", "default": 0.01, "min": 0.001, "max": 0.1},
            {"name": "max_pyramids", "label": "最大加仓次数", "type": "int", "default": 4, "min": 1, "max": 10},
        ],
        "indicators": ["donchian_upper", "donchian_lower", "atr"],
    },
    "ATRBreakout": {
        "class": ATRBreakoutStrategy,
        "name": "ATR 突破策略",
        "description": "均线为中轴，价格突破 ATR 通道入场",
        "params": [
            {"name": "period_ma", "label": "均线周期", "type": "int", "default": 14, "min": 5, "max": 120},
            {"name": "atr_period", "label": "ATR周期", "type": "int", "default": 14, "min": 5, "max": 60},
            {"name": "atr_mult", "label": "ATR倍数", "type": "float", "default": 0.3, "min": 0.1, "max": 5.0},
        ],
        "indicators": ["ma_fast", "atr_upper", "atr_lower"],
    },
    "RUMI": {
        "class": RUMIStrategy,
        "name": "RUMI 趋势策略",
        "description": "基于 RUMI 零轴突破与 ATR 风险控制",
        "params": [
            {"name": "fast_period", "label": "快线周期", "type": "int", "default": 5, "min": 2, "max": 30},
            {"name": "slow_period", "label": "慢线周期", "type": "int", "default": 60, "min": 10, "max": 200},
            {"name": "rumi_window", "label": "RUMI平滑", "type": "int", "default": 20, "min": 5, "max": 80},
            {"name": "atr_period", "label": "ATR周期", "type": "int", "default": 20, "min": 5, "max": 80},
            {
                "name": "trailing_percent",
                "label": "止损百分比",
                "type": "float",
                "default": 0.01,
                "min": 0.001,
                "max": 0.2,
            },
            {"name": "risk_pct", "label": "风险比例", "type": "float", "default": 0.005, "min": 0.001, "max": 0.1},
            {"name": "capital", "label": "策略资金", "type": "float", "default": 100000, "min": 1000, "max": 100000000},
        ],
        "indicators": ["rumi", "atr"],
    },
    "RBreaker": {
        "class": RBreakerStrategy,
        "name": "R-Breaker 策略",
        "description": "结合观察价、反转价与突破价的日内/多周期策略",
        "params": [
            {"name": "observe_percent", "label": "观察系数", "type": "float", "default": 0.35, "min": 0.05, "max": 1.0},
            {"name": "reverse_percent", "label": "反转系数", "type": "float", "default": 0.07, "min": 0.01, "max": 0.5},
            {"name": "break_percent", "label": "突破系数", "type": "float", "default": 0.25, "min": 0.05, "max": 1.0},
            {"name": "atr_period", "label": "ATR周期", "type": "int", "default": 14, "min": 5, "max": 60},
            {
                "name": "atr_mult_stoploss",
                "label": "止损ATR倍数",
                "type": "float",
                "default": 1.5,
                "min": 0.5,
                "max": 5.0,
            },
            {
                "name": "atr_mult_takeprofit",
                "label": "止盈ATR倍数",
                "type": "float",
                "default": 3.0,
                "min": 0.5,
                "max": 10.0,
            },
        ],
        "indicators": ["rbreaker_buy_setup", "rbreaker_sell_setup", "rbreaker_buy_enter", "rbreaker_sell_enter", "atr"],
    },
    "Grid": {
        "class": GridStrategy,
        "name": "网格交易策略",
        "description": "低买高卖网格震荡市场，自动低买高卖赚取波动收益",
        "params": [
            {"name": "grid_size", "label": "网格间距(%)", "type": "float", "default": 0.02, "min": 0.001, "max": 0.1},
            {"name": "grid_count", "label": "网格层数", "type": "int", "default": 10, "min": 2, "max": 50},
            {"name": "upper_price", "label": "价格上限", "type": "float", "default": 0.0, "min": 0, "max": 9999},
            {"name": "lower_price", "label": "价格下限", "type": "float", "default": 0.0, "min": 0, "max": 9999},
            {"name": "base_volume", "label": "基础交易量", "type": "int", "default": 100, "min": 1, "max": 100000},
            {"name": "max_position", "label": "最大持仓", "type": "int", "default": 10000, "min": 100, "max": 1000000},
        ],
        "indicators": ["grid_position"],
    },
}


# ─── 策略库（backtrader_web 119 个策略）─────────────────────────────────────
# 必须在 STRATEGY_REGISTRY 定义完成后再做合并，否则会出现 NameError
try:
    from .library_loader import discover_library_strategies

    _library_registry = discover_library_strategies()
    for _key, _info in _library_registry.items():
        if _key not in STRATEGY_REGISTRY:
            STRATEGY_REGISTRY[_key] = _info
except Exception as _exc:
    import logging

    logging.getLogger(__name__).exception("策略库加载失败")
    pass  # 策略库加载失败不影响内置策略


def get_strategy_list() -> list:
    return [
        {
            "id": key,
            "name": info["name"],
            "description": info["description"],
            "params": info["params"],
            "indicators": info["indicators"],
        }
        for key, info in STRATEGY_REGISTRY.items()
    ]


def get_strategy_class(strategy_id: str):
    """查找策略类。优先级：alias_map → 内置 STRATEGY_REGISTRY → library 动态注册。"""
    # 注意：market-sentiment-stability 和 sijia-four-price 不在此映射表中
    # 它们作为用户自定义策略通过 strategy_code 运行，不映射到内置类
    alias_map = {
        "ma-crossover": "MACross",
        "signal-sma-cross": "MACross",
        "boll-revert": "BollingerBand",
        "rsi": "RSI",
        "momentum": "Momentum",
        "sma-hold": "SMAHold",
        "turtle-donchian": "DonchianATR",
        "atr": "ATRBreakout",
        "atr-intraday-breakout": "ATRBreakout",
        "rumi-zero-cross": "RUMI",
    }
    normalized = alias_map.get(strategy_id, strategy_id)
    # 1. 内置策略（含已合并的 library 策略）
    if normalized in STRATEGY_REGISTRY:
        return STRATEGY_REGISTRY[normalized]["class"]
    # 2. 直接从 library_loader 查找（strategy_id 为目录名格式，如 "002_dual_ma"）
    try:
        from .library_loader import get_library_strategy

        cls = get_library_strategy(strategy_id)
        if cls is not None:
            return cls
    except Exception as _exc:
        logger.exception("Suppressed error in __init__")
        pass
    return None


__all__ = [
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
    "GridStrategy",
    "STRATEGY_REGISTRY",
    "get_strategy_list",
    "get_strategy_class",
]
