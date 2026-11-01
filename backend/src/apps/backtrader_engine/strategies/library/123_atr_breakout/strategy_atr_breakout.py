#!/usr/bin/env python
"""ATR breakout strategy.

Enters long when price breaks the recent 20-bar high and exits on an
ATR-based dynamic stop. The stop can optionally trail the price.
"""

import backtrader as bt


class ATRBreakoutStrategy(bt.Strategy):
    """Breakout strategy with an ATR-based dynamic stop."""

    params = (
        ("atr_period", 14),
        ("atr_mult", 2.0),
        ("use_trailing", True),
    )

    def __init__(self):
        super().__init__()
        self.highest = bt.ind.Highest(self.data.high, period=20)
        self.atr = bt.ind.ATR(period=self.p.atr_period)
        self.order = None
        self.stop_price = None

    def notify_order(self, order):
        super().notify_order(order)
        if order.status == order.Completed and order.isbuy() and self.position:
            self.stop_price = order.executed.price - self.p.atr_mult * self.atr[0]
        elif order.status == order.Completed and not self.position:
            self.stop_price = None
        if order.status not in [order.Submitted, order.Accepted]:
            self.order = None

    def next(self):
        super().next()
        if self.order:
            return

        price = max(self.data.close[0], 0.01)
        size = max(1, int(self.broker.get_cash() / price))

        if not self.position:
            if self.data.close[0] > self.highest[-1] and size > 0:
                self.order = self.buy(size=size)
        else:
            current_stop = self.data.close[0] - self.p.atr_mult * self.atr[0]
            if self.p.use_trailing:
                self.stop_price = current_stop if self.stop_price is None else max(self.stop_price, current_stop)
            else:
                self.stop_price = self.stop_price if self.stop_price is not None else current_stop
            if self.stop_price is not None and self.data.close[0] < self.stop_price:
                self.order = self.close()
