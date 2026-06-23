"""Backtrader 策略基础类。"""

import builtins
import os
from typing import Any

import backtrader as bt

_VERBOSE_STRATEGY_LOGGING = str(os.getenv("ART_BACKTRADER_VERBOSE_LOGS", "")).strip().lower() in {
    "1",
    "true",
    "yes",
    "on",
}


class BaseStrategy(bt.Strategy):
    """所有回测策略的通用基类。"""

    params = tuple()
    plotinfo = dict(subplot=True)
    plotlines = dict()

    def __new__(cls, *args, **kwargs):
        obj = super().__new__(cls)
        obj._bootstrap_runtime_state()
        return obj

    def __init__(self):
        super().__init__()
        self._bootstrap_runtime_state()

    def _bootstrap_runtime_state(self):
        self.trades = []
        self._open_trade: dict | None = None
        self._pending_order_refs: set[int] = set()
        self._pending_signal_log: list[dict[str, Any]] = []
        self._kline_data = []
        self._indicator_data = {}
        self._equity_curve = []
        self._drawdown_curve = []
        self._initial_cash = None
        self._data_count = 0

    def start(self):
        if self._initial_cash is None:
            self._initial_cash = self.broker.getvalue()

    def log(self, txt, dt=None):
        if not _VERBOSE_STRATEGY_LOGGING:
            return
        dt = dt or self.datas[0].datetime.date(0)
        builtins.print(f"[{dt.isoformat()}] {txt}")

    def next(self):
        self._record_kline()
        self._record_equity()

    def _record_kline(self):
        data = self.datas[0]
        dt = data.datetime.date(0)
        self._kline_data.append(
            {
                "date": dt.strftime("%Y-%m-%d"),
                "open": float(data.open[0]),
                "high": float(data.high[0]),
                "low": float(data.low[0]),
                "close": float(data.close[0]),
                "volume": float(data.volume[0]) if data.volume[0] else 0,
            }
        )

    def _record_equity(self):
        dt = self.datas[0].datetime.date(0)
        value = self.broker.getvalue()
        self._equity_curve.append(
            {
                "date": dt.strftime("%Y-%m-%d"),
                "value": round(value, 2),
            }
        )

    def record_signal(self, side: str, *, reason: str = "", size: float | None = None):
        dt = self.datas[0].datetime.date(0)
        self._pending_signal_log.append(
            {
                "date": dt.strftime("%Y-%m-%d"),
                "side": str(side).lower(),
                "reason": reason or "",
                "size": None if size is None else float(size),
            }
        )

    def buy(self, *args, **kwargs):
        self.record_signal("buy", reason=kwargs.pop("signal_reason", ""))
        order = super().buy(*args, **kwargs)
        if order is not None:
            self._pending_order_refs.add(order.ref)
        return order

    def sell(self, *args, **kwargs):
        self.record_signal("sell", reason=kwargs.pop("signal_reason", ""))
        order = super().sell(*args, **kwargs)
        if order is not None:
            self._pending_order_refs.add(order.ref)
        return order

    def close(self, *args, **kwargs):
        side = kwargs.pop("signal_side", "sell" if self.position.size > 0 else "buy")
        self.record_signal(side, reason=kwargs.pop("signal_reason", "close"))
        order = super().close(*args, **kwargs)
        if order is not None:
            self._pending_order_refs.add(order.ref)
        return order

    def _create_trade_row(
        self,
        *,
        dt,
        side: str,
        price: float,
        volume: float,
        commission: float,
        pnl: float = 0,
        pnl_rate: float = 0,
        holding_days: int = 0,
    ):
        abs_volume = abs(float(volume))
        return {
            "date": dt.strftime("%Y-%m-%d"),
            "side": side,
            "price": round(float(price), 2),
            "volume": int(abs_volume) if abs_volume.is_integer() else round(abs_volume, 6),
            "amount": round(float(price * abs_volume), 2),
            "commission": round(float(commission), 2),
            "pnl": round(float(pnl), 2),
            "pnl_rate": round(float(pnl_rate), 2),
            "holding_days": int(holding_days or 0),
        }

    def _open_position_trade(self, order, dt):
        size = float(order.executed.size)
        side = "buy" if size > 0 else "sell"
        self._open_trade = {
            "side": side,
            "price": float(order.executed.price),
            "date": dt,
            "volume": abs(size),
            "commission": float(order.executed.comm),
        }
        self.trades.append(
            self._create_trade_row(
                dt=dt,
                side=side,
                price=order.executed.price,
                volume=size,
                commission=order.executed.comm,
            )
        )

    def _close_position_trade(self, order, dt):
        size = float(order.executed.size)
        close_side = "sell" if size < 0 else "buy"
        open_trade = self._open_trade
        entry_price = float(open_trade["price"]) if open_trade else float(order.executed.price)
        entry_volume = float(open_trade["volume"]) if open_trade else abs(size)
        entry_date = open_trade["date"] if open_trade else dt
        direction = 1 if open_trade and open_trade["side"] == "buy" else -1
        pnl = (float(order.executed.price) - entry_price) * abs(size) * direction
        pnl_rate = (pnl / (entry_price * entry_volume) * 100) if entry_price > 0 and entry_volume > 0 else 0
        holding_days = (dt - entry_date).days if entry_date else 0

        for trade in reversed(self.trades):
            if (
                trade.get("side") == (open_trade["side"] if open_trade else ("buy" if direction > 0 else "sell"))
                and trade.get("pnl", 0) == 0
            ):
                trade["pnl"] = round(float(pnl), 2)
                trade["pnl_rate"] = round(float(pnl_rate), 2)
                trade["holding_days"] = holding_days
                break

        self.trades.append(
            self._create_trade_row(
                dt=dt,
                side=close_side,
                price=order.executed.price,
                volume=size,
                commission=order.executed.comm,
                pnl=pnl,
                pnl_rate=pnl_rate,
                holding_days=holding_days,
            )
        )
        self._open_trade = None

    def notify_order(self, order):
        if order.status in [order.Submitted, order.Accepted]:
            return

        self._pending_order_refs.discard(order.ref)
        dt = self.datas[0].datetime.date(0)
        if order.status in [order.Completed]:
            previous_position_size = self.position.size - order.executed.size
            current_position_size = self.position.size

            if previous_position_size == 0 and current_position_size != 0:
                self._open_position_trade(order, dt)
            elif previous_position_size != 0 and current_position_size == 0:
                self._close_position_trade(order, dt)
            elif previous_position_size * current_position_size < 0:
                self._close_position_trade(order, dt)
                self._open_position_trade(order, dt)
        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            self.log(f"订单失败: {order.status}")

    def get_kline_data(self) -> list[dict]:
        return self._kline_data

    def get_indicators(self) -> dict[str, list]:
        return self._indicator_data

    def get_trades(self) -> list[dict]:
        return self.trades

    def get_equity_curve(self) -> list[dict]:
        return self._equity_curve

    def get_drawdown_curve(self) -> list[dict]:
        if not self._equity_curve:
            return []
        peak = self._equity_curve[0]["value"] if self._equity_curve else 0
        drawdown_curve = []
        for point in self._equity_curve:
            value = point["value"]
            if value > peak:
                peak = value
            drawdown = (value - peak) / peak * 100 if peak > 0 else 0
            drawdown_curve.append(
                {
                    "date": point["date"],
                    "drawdown": round(drawdown, 2),
                }
            )
        return drawdown_curve

    def get_meta(self) -> dict:
        return {
            "signal_count": len(self._pending_signal_log),
            "signals": self._pending_signal_log,
            "pending_order_count": len(self._pending_order_refs),
        }
