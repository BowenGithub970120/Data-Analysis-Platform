"""ATR 突破策略。"""

import backtrader as bt

from .base import BaseStrategy


class ATRBreakoutStrategy(BaseStrategy):
    params = (
        ("period_ma", 14),
        ("atr_period", 14),
        ("atr_mult", 0.3),
    )

    def __init__(self):
        super().__init__()
        self.atr = bt.indicators.ATR(self.data, period=self.params.atr_period)
        self.ma = bt.indicators.SimpleMovingAverage(self.data.close, period=self.params.period_ma)
        self._ind_dates: list[str] = []
        self._ind_close: list[float] = []
        self._ind_ma: list[float | None] = []
        self._ind_upper: list[float | None] = []
        self._ind_lower: list[float | None] = []
        self._ind_volume: list[float] = []

    def next(self):
        super().next()
        upper = float(self.ma[0] + self.params.atr_mult * self.atr[0]) if len(self) >= self.params.period_ma else None
        lower = float(self.ma[0] - self.params.atr_mult * self.atr[0]) if len(self) >= self.params.period_ma else None
        self._ind_dates.append(self.datas[0].datetime.date(0).strftime("%Y-%m-%d"))
        self._ind_close.append(float(self.data.close[0]))
        self._ind_ma.append(float(self.ma[0]) if len(self) >= self.params.period_ma else None)
        self._ind_upper.append(upper)
        self._ind_lower.append(lower)
        self._ind_volume.append(float(self.data.volume[0]) if self.data.volume[0] else 0)
        if upper is None or lower is None:
            return
        if not self.position and self.data.close[0] > upper:
            self.buy()
        elif self.position and self.data.close[0] < lower:
            self.close()

    def get_indicators(self) -> dict[str, list]:
        return {
            "dates": self._ind_dates,
            "close": self._ind_close,
            "ma_fast": self._ind_ma,
            "atr_upper": self._ind_upper,
            "atr_lower": self._ind_lower,
            "volume": self._ind_volume,
        }
