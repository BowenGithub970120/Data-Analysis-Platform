"""均线持有策略。"""

import backtrader as bt

from .base import BaseStrategy


class SMAHoldStrategy(BaseStrategy):
    params = (
        ("period_value", 15),
        ("hold_bars", 5),
    )

    def __init__(self):
        super().__init__()
        self.sma = bt.indicators.SimpleMovingAverage(self.data.close, period=self.params.period_value)
        self.bar_executed = 0
        self._ind_dates: list[str] = []
        self._ind_close: list[float] = []
        self._ind_sma: list[float | None] = []
        self._ind_volume: list[float] = []

    def next(self):
        super().next()
        self._ind_dates.append(self.datas[0].datetime.date(0).strftime("%Y-%m-%d"))
        self._ind_close.append(float(self.data.close[0]))
        self._ind_sma.append(float(self.sma[0]) if len(self) >= self.params.period_value else None)
        self._ind_volume.append(float(self.data.volume[0]) if self.data.volume[0] else 0)
        if not self.position and self.data.close[0] > self.sma[0]:
            size = int(self.broker.getcash() / max(self.data.close[0], 1))
            if size > 0:
                self.buy(size=size)
                self.bar_executed = len(self)
        elif self.position and len(self) >= (self.bar_executed + self.params.hold_bars):
            self.close()

    def get_indicators(self) -> dict[str, list]:
        return {
            "dates": self._ind_dates,
            "close": self._ind_close,
            "ma_fast": self._ind_sma,
            "volume": self._ind_volume,
        }
