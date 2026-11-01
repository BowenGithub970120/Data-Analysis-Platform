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
        "db_id": "builtin_ma_cross",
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
        "db_id": "builtin_bollinger_band",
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
        "db_id": "builtin_rsi",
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
        "db_id": "builtin_momentum",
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
        "db_id": "builtin_sma_hold",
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
        "db_id": "builtin_donchian_atr",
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
        "db_id": "builtin_atr_breakout",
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
        "db_id": "builtin_rumi",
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
        "db_id": "builtin_rbreaker",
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
        "db_id": "builtin_grid",
    },
}


# ═══════════════════════════════════════════════════════════════════════════
# 策略统一真源已迁移至 quant_strategies 表（10 builtin + 121 library = 131 行）。
# 下方两个公开函数仅作为兼容层——运行时核心链路（回测、列表、源码获取）均已直接走 DB。
# 如果需要策略类对象，使用 compile_user_strategy(strategy_code) 从 DB code 编译。
# ═══════════════════════════════════════════════════════════════════════════


def get_strategy_list() -> list:
    """获取全量策略列表（统一真源：quant_strategies DB 表）。"""
    try:
        from backend.src.db.engine import SessionLocal
        from backend.src.db.models.strategy import Strategy

        with SessionLocal() as db:
            rows = db.query(Strategy).filter(Strategy.deleted_at.is_(None)).order_by(Strategy.id).all()
        import json as _json

        result = []
        for r in rows:
            params_list = []
            if r.params:
                try:
                    raw = _json.loads(r.params) if isinstance(r.params, str) else r.params
                    if isinstance(raw, dict):
                        for pname, pval in raw.items():
                            if isinstance(pval, dict):
                                params_list.append({"name": pname, **pval})
                            else:
                                params_list.append({"name": pname, "default": pval})
                except Exception:
                    pass
            result.append(
                {
                    "id": r.id,
                    "name": r.name,
                    "description": r.description or "",
                    "category": r.category or "",
                    "owner_scope": r.owner_scope or "user",
                    "origin": r.origin or "",
                    "params": params_list,
                }
            )
        return result
    except Exception as _e:
        logger.warning("[get_strategy_list] DB 不可用，回退内置 10 个策略")
        return [
            {
                "id": info.get("db_id", key),
                "name": info["name"],
                "description": info["description"],
                "category": "",
                "owner_scope": "system",
                "origin": "builtin",
                "params": info["params"],
            }
            for key, info in STRATEGY_REGISTRY.items()
        ]


def get_strategy_class(strategy_id: str):
    """查找策略类。优先级：STRATEGY_REGISTRY（内置 10 个）→ DB code 动态编译。

    注意：运行时核心链路已不再调用本函数（build_strategy_class / _get_strategy_class 都走 DB），
    这里保留作为兼容层与调试用。
    """
    # 先查内置 10 个（DB 里也有对应 builtin_* 行，但 class 对象直接 import 更快）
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
    if normalized in STRATEGY_REGISTRY:
        return STRATEGY_REGISTRY[normalized]["class"]

    # 再查 DB
    try:
        from backend.src.apps.backtrader_engine.user_strategy_loader import compile_user_strategy
        from backend.src.db.engine import SessionLocal
        from backend.src.db.models.strategy import Strategy

        with SessionLocal() as db:
            row = db.query(Strategy).filter(Strategy.id == strategy_id).first()
        if row and row.code:
            cls, _ = compile_user_strategy(row.code, trusted=row.owner_scope == "system")
            return cls
    except Exception as _e:
        logger.debug("[get_strategy_class] DB 查询失败 %s: %s", strategy_id, _e)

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
