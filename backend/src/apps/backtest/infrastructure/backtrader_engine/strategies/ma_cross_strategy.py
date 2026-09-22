"""双均线交叉策略。"""

import backtrader as bt

from .base import BaseStrategy


class MACrossStrategy(BaseStrategy):
    params = (
        ("fast_period", 5),
        ("slow_period", 20),
        ("stop_loss", 0.08),  # 止损比例，0 表示不启用
        ("take_profit", 0.15),  # 止盈比例，0 表示不启用
    )

    def __init__(self):
        super().__init__()
        self.ma_fast = bt.indicators.SMA(self.data.close, period=self.params.fast_period, plotname="MA_Fast")
        self.ma_slow = bt.indicators.SMA(self.data.close, period=self.params.slow_period, plotname="MA_Slow")
        self.crossover = bt.indicators.CrossOver(self.ma_fast, self.ma_slow)
        self.buy_signal = False
        self.sell_signal = False
        self._entry_price: float | None = None  # 记录入场价，用于止盈止损
        self._ind_dates: list[str] = []
        self._ind_close: list[float] = []
        self._ind_ma_fast: list[float | None] = []
        self._ind_ma_slow: list[float | None] = []
        self._ind_volume: list[float] = []

    def next(self):
        super().next()
        self._ind_dates.append(self.datas[0].datetime.date(0).strftime("%Y-%m-%d"))
        self._ind_close.append(float(self.data.close[0]))
        self._ind_ma_fast.append(float(self.ma_fast[0]) if len(self.ma_fast) > 0 else None)
        self._ind_ma_slow.append(float(self.ma_slow[0]) if len(self.ma_slow) > 0 else None)
        self._ind_volume.append(float(self.data.volume[0]) if self.data.volume[0] else 0)
        if not self.position:
            if self.crossover > 0:
                self.buy()
                self.buy_signal = True
                self.sell_signal = False
        else:
            current_price = float(self.data.close[0])
            # 止损止盈检查（仅当参数大于0时启用）
            hit_stop = (
                self.params.stop_loss > 0
                and self._entry_price is not None
                and current_price <= self._entry_price * (1 - self.params.stop_loss)
            )
            hit_target = (
                self.params.take_profit > 0
                and self._entry_price is not None
                and current_price >= self._entry_price * (1 + self.params.take_profit)
            )
            if self.crossover < 0 or hit_stop or hit_target:
                self.sell()
                self.sell_signal = True
                self.buy_signal = False
                self._entry_price = None

    def notify_order(self, order):
        super().notify_order(order)
        if order.status == order.Completed and order.isbuy():
            self._entry_price = float(order.executed.price)

    def get_indicators(self) -> dict[str, list]:
        return {
            "dates": self._ind_dates,
            "close": self._ind_close,
            "ma_fast": self._ind_ma_fast,
            "ma_slow": self._ind_ma_slow,
            "volume": self._ind_volume,
        }
