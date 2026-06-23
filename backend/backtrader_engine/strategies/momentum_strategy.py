"""动量策略。"""

import backtrader as bt

from .base import BaseStrategy


class MomentumStrategy(BaseStrategy):
    params = (
        ("period", 10),
        ("threshold", 0.0),
    )

    def __init__(self):
        super().__init__()
        self.momentum = bt.indicators.Momentum(self.data.close, period=self.params.period)
        self._ind_dates: list[str] = []
        self._ind_close: list[float] = []
        self._ind_momentum: list[float | None] = []
        self._ind_volume: list[float] = []

    def next(self):
        super().next()
        self._ind_dates.append(self.datas[0].datetime.date(0).strftime("%Y-%m-%d"))
        self._ind_close.append(float(self.data.close[0]))
        self._ind_momentum.append(float(self.momentum[0]) if len(self) > self.params.period else None)
        self._ind_volume.append(float(self.data.volume[0]) if self.data.volume[0] else 0)
        if not self.position and self.momentum[0] > self.params.threshold:
            self.buy()
        elif self.position and self.momentum[0] < self.params.threshold:
            self.close()

    def get_indicators(self) -> dict[str, list]:
        return {
            "dates": self._ind_dates,
            "close": self._ind_close,
            "momentum": self._ind_momentum,
            "volume": self._ind_volume,
        }
