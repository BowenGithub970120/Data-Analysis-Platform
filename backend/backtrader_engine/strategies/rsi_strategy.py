"""RSI 策略。"""

import backtrader as bt

from .base import BaseStrategy


class RSIStrategy(BaseStrategy):
    params = (
        ("period", 14),
        ("oversold", 30),
        ("overbought", 70),
    )

    def __init__(self):
        super().__init__()
        self.rsi = bt.indicators.RSI(self.data.close, period=self.params.period)
        self._ind_dates: list[str] = []
        self._ind_close: list[float] = []
        self._ind_rsi: list[float | None] = []
        self._ind_volume: list[float] = []

    def next(self):
        super().next()
        self._ind_dates.append(self.datas[0].datetime.date(0).strftime("%Y-%m-%d"))
        self._ind_close.append(float(self.data.close[0]))
        self._ind_rsi.append(float(self.rsi[0]) if len(self) >= self.params.period else None)
        self._ind_volume.append(float(self.data.volume[0]) if self.data.volume[0] else 0)
        if not self.position and self.rsi[0] < self.params.oversold:
            self.buy()
        elif self.position and self.rsi[0] > self.params.overbought:
            self.close()

    def get_indicators(self) -> dict[str, list]:
        return {
            "dates": self._ind_dates,
            "close": self._ind_close,
            "rsi": self._ind_rsi,
            "volume": self._ind_volume,
        }
