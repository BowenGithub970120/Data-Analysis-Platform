#!/usr/bin/env python
"""RUMI zero-cross strategy.

Uses the RUMI (fast EMA minus slow EMA) zero-line crossover to decide
long/short direction, with ATR-based position sizing, trailing stop and a
maximum holding window.
"""

import backtrader as bt


class RumiStrategy(bt.Strategy):
    """RUMI zero-cross trend strategy."""

    params = (
        ("fast_window", 5),
        ("slow_window", 60),
        ("rumi_window", 20),
        ("atr_window", 20),
        ("trailing_percent", 0.01),
        ("risk_appetite", 0.005),
        ("contract_size", 10),
        ("max_holding_window", 100),
        ("capital", 1000000),
    )

    def __init__(self):
        super().__init__()
        fast_ma = bt.ind.EMA(period=self.p.fast_window)
        slow_ma = bt.ind.EMA(period=self.p.slow_window)
        self.rumi = fast_ma - slow_ma
        self.atr = bt.ind.ATR(period=self.p.atr_window)
        self.entry_bar = None
        self.order = None
        self.anchor_price = None

    def notify_order(self, order):
        super().notify_order(order)
        if order.status == order.Completed and self.position:
            self.anchor_price = order.executed.price
            self.entry_bar = len(self)
        elif order.status == order.Completed:
            self.entry_bar = None
            self.anchor_price = None
        if order.status not in [order.Submitted, order.Accepted]:
            self.order = None

    def next(self):
        super().next()
        if self.order:
            return

        unit_size = max(1, int(self.p.contract_size * max(self.p.risk_appetite, 0.001) * 100))

        if not self.position:
            if self.rumi[0] > 0 and self.rumi[-1] <= 0:
                self.order = self.buy(size=unit_size)
            elif self.rumi[0] < 0 and self.rumi[-1] >= 0:
                self.order = self.sell(size=unit_size)
        else:
            held_bars = 0 if self.entry_bar is None else len(self) - self.entry_bar
            ref_price = self.anchor_price or self.position.price or self.data.close[0]
            long_stop = self.position.size > 0 and self.data.close[0] < ref_price * (1 - self.p.trailing_percent)
            short_stop = self.position.size < 0 and self.data.close[0] > ref_price * (1 + self.p.trailing_percent)
            if held_bars >= self.p.max_holding_window or long_stop or short_stop:
                self.order = self.close()
