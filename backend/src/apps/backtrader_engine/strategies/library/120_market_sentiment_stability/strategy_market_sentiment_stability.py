#!/usr/bin/env python
"""Market sentiment stability intraday timing strategy.

Opens intraday positions based on the MSS (market sentiment stability)
threshold and the morning/noon directional bias, with an optional second
opening window and a fixed stop-loss threshold.
"""

import backtrader as bt


class MarketSentimentStrategy(bt.Strategy):
    """Intraday timing strategy driven by sentiment stability."""

    params = (
        ("mss_threshold", 0.0009),
        ("stop_loss_threshold", -0.005),
        ("transaction_cost", 0.0002),
        ("open_twice", True),
        ("obs_window", 50),
        ("noon_obs_window", 51),
        ("morning_begin", "09:16:00"),
        ("morning_end", "11:30:00"),
        ("afternoon_begin", "11:12:00"),
        ("afternoon_end", "15:15:00"),
    )

    def __init__(self):
        super().__init__()
        self.entry_price = None
        self.order = None

    def notify_order(self, order):
        super().notify_order(order)
        if order.status == order.Completed and self.position:
            self.entry_price = order.executed.price
        elif order.status == order.Completed:
            self.entry_price = None
        if order.status not in [order.Submitted, order.Accepted]:
            self.order = None

    def next(self):
        super().next()
        if self.order or len(self.data) < max(self.p.obs_window, self.p.noon_obs_window):
            return

        price = max(self.data.close[0], 0.01)
        size = max(1, int(self.broker.get_cash() / price))

        if not self.position:
            if (
                self.data.close[0] > self.data.close[-self.p.obs_window]
                and self.data.close[0] - self.data.open[0] > self.p.mss_threshold
                and size > 0
            ):
                self.order = self.buy(size=size)
            elif (
                self.p.open_twice
                and self.data.close[0] < self.data.close[-self.p.noon_obs_window]
                and self.data.open[0] - self.data.close[0] > self.p.mss_threshold
                and size > 0
            ):
                self.order = self.sell(size=size)
        elif self.entry_price is not None:
            if self.position.size > 0:
                loss_ratio = (self.data.close[0] - self.entry_price) / self.entry_price
            else:
                loss_ratio = (self.entry_price - self.data.close[0]) / self.entry_price
            if loss_ratio <= self.p.stop_loss_threshold:
                self.order = self.close()
