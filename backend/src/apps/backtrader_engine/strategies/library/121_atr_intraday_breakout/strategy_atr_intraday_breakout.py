#!/usr/bin/env python
"""ATR intraday breakout strategy.

Builds dynamic upper/lower bands from a moving average plus an ATR multiple.
A close above the upper band goes long, a close below the lower band goes
short; positions are closed when price crosses back through the midline.
"""

import backtrader as bt


class ATRIntradayBreakoutStrategy(bt.Strategy):
    """ATR band breakout strategy for intraday trading."""

    params = (
        ("period_atr", 14),
        ("period_ma", 14),
        ("atr_mult", 0.3),
        ("printlog", True),
    )

    def __init__(self):
        super().__init__()
        self.atr = bt.ind.ATR(period=self.p.period_atr)
        self.mid = bt.ind.SMA(period=self.p.period_ma)
        self.order = None

    def notify_order(self, order):
        super().notify_order(order)
        if order.status not in [order.Submitted, order.Accepted]:
            self.order = None

    def next(self):
        super().next()
        if self.order:
            return

        upper = self.mid[0] + self.atr[0] * self.p.atr_mult
        lower = self.mid[0] - self.atr[0] * self.p.atr_mult
        price = max(self.data.close[0], 0.01)
        size = max(1, int(self.broker.get_cash() / price))

        if not self.position:
            if self.data.close[0] > upper and size > 0:
                self.order = self.buy(size=size)
            elif self.data.close[0] < lower and size > 0:
                self.order = self.sell(size=size)
        elif self.position.size > 0 and self.data.close[0] < self.mid[0]:
            self.order = self.close()
        elif self.position.size < 0 and self.data.close[0] > self.mid[0]:
            self.order = self.close()
