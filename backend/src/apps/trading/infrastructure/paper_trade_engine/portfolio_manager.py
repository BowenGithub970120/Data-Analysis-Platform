"""
portfolio_manager.py
====================
资金与持仓管理器。

支持：
  - 现金余额管理（买入扣款，卖出入账）
  - 持仓快照（symbol → 数量/成本/市值）
  - 每日盈亏统计
  - 组合净值曲线
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


class Position:
    """单标的持仓"""

    def __init__(self, symbol: str):
        self.symbol = symbol
        self.quantity: float = 0.0
        self.avg_cost: float = 0.0
        self.realized_pnl: float = 0.0
        self.last_price: float = 0.0

    @property
    def market_value(self) -> float:
        reference_price = self.last_price if self.last_price > 0 else self.avg_cost
        return self.quantity * reference_price

    def update_market_value(self, current_price: float) -> float:
        """用最新价更新持仓市值，返回浮动盈亏"""
        self.last_price = current_price
        return (current_price - self.avg_cost) * self.quantity

    def buy(self, qty: float, price: float):
        """买入：更新加权平均成本"""
        total_cost = self.avg_cost * self.quantity + price * qty
        self.quantity += qty
        self.avg_cost = total_cost / self.quantity if self.quantity > 0 else 0
        self.last_price = price

    def sell(self, qty: float, price: float) -> float:
        """
        卖出：计算已实现盈亏，返回已实现盈亏值。
        qty 不可超过持仓数量。
        """
        if qty > self.quantity + 1e-8:
            raise ValueError(f"{self.symbol} 持仓不足，当前 {self.quantity:.4f}，卖出 {qty:.4f}")

        realized = (price - self.avg_cost) * qty
        self.realized_pnl += realized
        self.quantity -= qty
        self.last_price = price
        if self.quantity < 1e-8:
            self.quantity = 0.0
            self.avg_cost = 0.0
            self.last_price = 0.0
        return realized

    def to_dict(self) -> dict:
        return {
            "symbol": self.symbol,
            "quantity": round(self.quantity, 4),
            "avg_cost": round(self.avg_cost, 4),
            "realized_pnl": round(self.realized_pnl, 4),
            "market_value": round(self.market_value, 2),
            "last_price": round(self.last_price, 4),
        }


class PortfolioManager:
    """账户资金与持仓管理器"""

    def __init__(self, account_id: str, initial_cash: float, commission_rate: float = 0.001):
        self.account_id = account_id
        self.initial_cash = initial_cash
        self.cash = initial_cash
        self.commission_rate = commission_rate
        self._positions: dict[str, Position] = {}
        self._pnl_history: list[dict] = []
        self.equity_history: list[dict] = []
        self._created_at = datetime.now(timezone.utc)

    def _record_equity_snapshot(self, price_map: dict[str, float] | None = None) -> None:
        if price_map:
            for symbol, price in price_map.items():
                pos = self._positions.get(symbol)
                if pos and pos.quantity > 0:
                    pos.update_market_value(price)
        snapshot = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "cash": round(self.cash, 2),
            "total_position_value": round(self.total_position_value, 2),
            "total_assets": round(self.total_equity, 2),
        }
        self.equity_history.append(snapshot)
        self.equity_history = self.equity_history[-2000:]

    # ── 持仓操作 ─────────────────────────────────────────────────────────

    def get_position(self, symbol: str) -> Position | None:
        return self._positions.get(symbol)

    def list_positions(self) -> list[dict]:
        return [p.to_dict() for p in self._positions.values() if p.quantity > 0]

    def process_fill(
        self,
        symbol: str,
        side: str,  # 'buy' | 'sell'
        qty: float,
        price: float,
        commission: float | None = None,
    ) -> dict:
        """
        处理成交：更新现金和持仓。

        返回 fill_result：
          cash_delta   - 现金变化
          commission   - 手续费
          realized_pnl - 已实现盈亏（仅 sell 时有效）
        """
        if commission is None:
            commission = qty * price * self.commission_rate

        if side == "buy":
            total_cost = qty * price + commission
            if self.cash < total_cost:
                raise ValueError(f"现金不足：需要 {total_cost:.2f}，当前 {self.cash:.2f}")

            self.cash -= total_cost
            pos = self._positions.setdefault(symbol, Position(symbol))
            pos.buy(qty, price)
            self._record_equity_snapshot({symbol: price})

            return {
                "cash_delta": -total_cost,
                "commission": commission,
                "realized_pnl": 0.0,
            }

        elif side == "sell":
            pos = self._positions.get(symbol)
            if pos is None or pos.quantity < qty - 1e-8:
                current_qty = pos.quantity if pos else 0
                raise ValueError(f"{symbol} 持仓不足：当前 {current_qty:.4f}，卖出 {qty:.4f}")

            realized_pnl = pos.sell(qty, price)
            proceeds = qty * price - commission
            self.cash += proceeds
            self._record_equity_snapshot({symbol: price})

            return {
                "cash_delta": proceeds,
                "commission": commission,
                "realized_pnl": realized_pnl,
            }

        else:
            raise ValueError(f"未知 side: {side}")

    # ── 账户概览 ─────────────────────────────────────────────────────────

    @property
    def total_position_value(self) -> float:
        return sum(p.market_value for p in self._positions.values() if p.quantity > 0)

    @property
    def total_equity(self) -> float:
        return self.cash + self.total_position_value

    @property
    def total_pnl(self) -> float:
        return self.total_equity - self.initial_cash

    @property
    def total_return(self) -> float:
        return self.total_pnl / self.initial_cash if self.initial_cash > 0 else 0

    def snapshot(self) -> dict:
        return {
            "account_id": self.account_id,
            "cash": round(self.cash, 2),
            "initial_cash": self.initial_cash,
            "total_position_value": round(self.total_position_value, 2),
            "total_equity": round(self.total_equity, 2),
            "total_pnl": round(self.total_pnl, 2),
            "total_return": round(self.total_return * 100, 4),
            "positions": self.list_positions(),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def update_prices(self, price_map: dict[str, float]) -> dict:
        """
        用最新行情更新所有持仓市值。
        price_map: {symbol: current_price}
        返回更新后的账户快照。
        """
        for symbol, price in price_map.items():
            pos = self._positions.get(symbol)
            if pos and pos.quantity > 0:
                pos.update_market_value(price)

        self._record_equity_snapshot()
        return self.snapshot()
