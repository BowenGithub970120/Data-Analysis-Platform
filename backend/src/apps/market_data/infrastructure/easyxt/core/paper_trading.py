"""
backend/easyxt_core/paper_trading.py
=====================================
EasyXT 路由专用模拟交易引擎适配层。

/api/easyxt/paper-trading/* 的兼容端点从此模块 import get_engine()。
实际撮合逻辑复用 backend.src.apps.trading.infrastructure.paper_trade_engine，避免重复实现。

DDD 编排豁免：easyxt_core 作为适配层，直接导入 trading/infrastructure 是合理的
适配器模式，不视为 DDD 分层违规。

注意：
  - /api/easyxt/paper-trading/* 与 /api/paper/* 是两个独立路由，互不干扰。
  - 本模块采用单例模式：每个 source 对应一个独立的引擎实例。
  - 引擎为纯内存态，进程重启后数据清零。
"""

import logging
from typing import Any

logger = logging.getLogger(__name__)

_DEFAULT_ACCOUNT_ID = "easyxt_paper"
_DEFAULT_INITIAL_CASH = 1_000_000.0


def _build_engine():
    """构建一个独立的撮合引擎实例"""
    from backend.src.apps.trading.infrastructure.paper_trade_engine import (
        MatchingEngine,
        OrderManager,
        PortfolioManager,
    )

    order_mgr = OrderManager()
    portfolio_mgr = PortfolioManager(
        account_id=_DEFAULT_ACCOUNT_ID,
        initial_cash=_DEFAULT_INITIAL_CASH,
    )
    engine = MatchingEngine(order_manager=order_mgr, portfolio_manager=portfolio_mgr)
    return engine, order_mgr, portfolio_mgr


_instances: dict[str, "EasyXTPaperEngine"] = {}


def get_engine(source: str | None = None) -> "EasyXTPaperEngine":
    """获取指定 source 对应的 EasyXTPaperEngine 单例"""
    key = source or "default"
    if key not in _instances:
        _instances[key] = EasyXTPaperEngine(source=key)
        logger.info("[EasyXT PaperTrading] 创建引擎实例，source=%s", key)
    return _instances[key]


class EasyXTPaperEngine:
    """EasyXT 模拟交易引擎适配器"""

    def __init__(self, source: str = "default"):
        self._source = source
        self._is_running = False
        try:
            self._engine, self._order_mgr, self._portfolio_mgr = _build_engine()
            self._available = True
        except Exception as e:
            logger.warning("[EasyXT PaperTrading] 撮合引擎初始化失败（降级模式）: %s", e)
            self._engine = None
            self._order_mgr = None
            self._portfolio_mgr = None
            self._available = False

    def get_status(self) -> dict[str, Any]:
        """返回引擎状态快照"""
        if not self._available or self._portfolio_mgr is None:
            return {
                "is_running": False,
                "available": False,
                "source": self._source,
                "message": "撮合引擎不可用",
            }

        positions = []
        try:
            for _, pos in self._portfolio_mgr._positions.items():
                positions.append(pos.to_dict())
        except Exception as e:
            logger.warning("[paper_trading] 读取持仓列表失败: %s", e)

        cash = getattr(self._portfolio_mgr, "cash", 0.0)
        total_pos_value = sum(p.get("market_value", 0) for p in positions)

        return {
            "is_running": self._is_running,
            "available": True,
            "source": self._source,
            "cash": cash,
            "total_value": cash + total_pos_value,
            "positions": positions,
            "order_count": len(getattr(self._order_mgr, "_orders", {})),
        }

    def place_order(
        self,
        symbol: str,
        side: str,
        volume: int,
        price: float | None = None,
    ) -> dict[str, Any]:
        """提交模拟委托"""
        if not self._available or self._engine is None:
            return {"success": False, "order_id": None, "message": "撮合引擎不可用"}

        try:
            order_side = "BUY" if side.lower() == "buy" else "SELL"
            order_type = "MARKET" if price is None else "LIMIT"

            order = self._engine.submit_order(
                account_id=_DEFAULT_ACCOUNT_ID,
                symbol=symbol,
                side=order_side,
                order_type=order_type,
                quantity=float(volume),
                price=price,
                current_price=price,
            )

            return {
                "success": True,
                "order_id": order.id,
                "message": f"委托已提交：{side.upper()} {symbol} x{volume}",
                "status": order.status.value if hasattr(order.status, "value") else str(order.status),
            }
        except Exception as e:
            logger.error("[EasyXT PaperTrading] 下单失败: %s", e)
            return {"success": False, "order_id": None, "message": str(e)}

    def start(self) -> bool:
        self._is_running = True
        logger.info("[EasyXT PaperTrading] 引擎已启动，source=%s", self._source)
        return True

    def stop(self) -> bool:
        self._is_running = False
        logger.info("[EasyXT PaperTrading] 引擎已停止，source=%s", self._source)
        return True

    def reset(self):
        try:
            self._engine, self._order_mgr, self._portfolio_mgr = _build_engine()
            self._available = True
            self._is_running = False
            logger.info("[EasyXT PaperTrading] 引擎已重置，source=%s", self._source)
        except Exception as e:
            logger.error("[EasyXT PaperTrading] 重置失败: %s", e)
            raise
