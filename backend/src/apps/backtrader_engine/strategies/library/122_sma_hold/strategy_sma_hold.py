#!/usr/bin/env python
"""Simple SMA hold strategy.

Buys a full position once the close stands above the SMA, then closes the
position after holding a fixed number of bars. Intended as a basic template
strategy.
"""

import backtrader as bt


class SimpleSMAStrategy(bt.Strategy):
    """SMA entry with fixed-bar holding period."""

    params = (
        ("maperiod", 15),
        ("exitbars", 5),
        ("printlog", False),
    )

    def __init__(self):
        super().__init__()
        self.sma = bt.ind.SMA(period=self.p.maperiod)
        self.bar_executed = 0
        self.order = None

    def notify_order(self, order):
        super().notify_order(order)
        if order.status == order.Completed and order.isbuy():
            self.bar_executed = len(self)
        if order.status not in [order.Submitted, order.Accepted]:
            self.order = None

    def next(self):
        super().next()
        if self.order:
            return

        if not self.position:
            if self.data.close[0] > self.sma[0]:
                size = max(1, int(self.broker.get_cash() / max(self.data.close[0], 0.01)))
                if size > 0:
                    self.order = self.buy(size=size)
        elif len(self) >= self.bar_executed + self.p.exitbars:
            self.order = self.close()
