"""Backtrader 策略包。

策略统一真源已迁移至 quant_strategies 表（10 builtin + 121 library = 131 行）。
本模块仅保留共享基类 BaseStrategy 与 DB 优先的兼容查询函数；内置策略的执行代码现在
直接从 quant_strategies 编译（见 user_strategy_loader.compile_user_strategy，trusted=True
时提供包上下文以解析 `from .base import BaseStrategy` 这类相对导入），不再依赖磁盘 .py 文件。
"""

import logging

from .base import BaseStrategy

logger = logging.getLogger(__name__)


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
                except Exception as e:
                    logger.warning("[get_strategy_list] 解析策略参数 JSON 失败, 跳过该项: %s", e)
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
        logger.warning("[get_strategy_list] DB 不可用: %s", _e)
        return []


def get_strategy_class(strategy_id: str):
    """查找策略类。统一真源为 quant_strategies DB（按 id 取 code 编译）。

    注意：运行时核心链路已不再调用本函数（build_strategy_class / _get_strategy_class 都走 DB），
    这里保留作为兼容层与调试用。
    """
    alias_map = {
        "ma-crossover": "builtin_ma_cross",
        "signal-sma-cross": "builtin_ma_cross",
        "boll-revert": "builtin_bollinger_band",
        "rsi": "builtin_rsi",
        "momentum": "builtin_momentum",
        "sma-hold": "builtin_sma_hold",
        "turtle-donchian": "builtin_donchian_atr",
        "atr": "builtin_atr_breakout",
        "atr-intraday-breakout": "builtin_atr_breakout",
        "rumi-zero-cross": "builtin_rumi",
    }
    normalized = alias_map.get(strategy_id, strategy_id)
    try:
        from backend.src.apps.backtrader_engine.user_strategy_loader import compile_user_strategy
        from backend.src.db.engine import SessionLocal
        from backend.src.db.models.strategy import Strategy

        with SessionLocal() as db:
            row = db.query(Strategy).filter(Strategy.id == normalized).first()
        if row and row.code:
            cls, _ = compile_user_strategy(row.code, trusted=row.owner_scope == "system")
            return cls
    except Exception as _e:
        logger.debug("[get_strategy_class] DB 查询失败 %s: %s", strategy_id, _e)

    return None


__all__ = [
    "BaseStrategy",
    "get_strategy_list",
    "get_strategy_class",
]
