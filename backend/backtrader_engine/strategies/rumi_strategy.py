"""RUMI 趋势策略。"""

import backtrader as bt

from .base import BaseStrategy


class RUMIStrategy(BaseStrategy):
    params = (
        ("fast_period", 5),
        ("slow_period", 60),
        ("rumi_window", 20),
        ("atr_period", 20),
        ("trailing_percent", 0.01),
        ("risk_pct", 0.005),
        ("capital", 100000),
    )

    def __init__(self):
        super().__init__()
        fast_sma = bt.indicators.SMA(self.data.close, period=self.params.fast_period)
        slow_wma = bt.indicators.WMA(self.data.close, period=self.params.slow_period)
        diff = fast_sma - slow_wma
        self.rumi = bt.indicators.SMA(diff, period=self.params.rumi_window)
        self.atr = bt.indicators.ATR(self.data, period=self.params.atr_period)
        self.entry_price = 0.0
        self._ind_dates: list[str] = []
        self._ind_close: list[float] = []
        self._ind_rumi: list[float | None] = []
        self._ind_atr: list[float | None] = []
        self._ind_volume: list[float] = []

    def _position_size(self) -> int:
        atr_value = float(self.atr[0]) if self.atr[0] else 0
        if atr_value <= 0:
            return 0
        risk_amount = self.params.capital * self.params.risk_pct
        return max(int(risk_amount / atr_value), 0)

    def next(self):
        super().next()
        self._ind_dates.append(self.datas[0].datetime.date(0).strftime("%Y-%m-%d"))
        self._ind_close.append(float(self.data.close[0]))
        self._ind_rumi.append(float(self.rumi[0]) if len(self) >= self.params.slow_period else None)
        self._ind_atr.append(float(self.atr[0]) if len(self) >= self.params.atr_period else None)
        self._ind_volume.append(float(self.data.volume[0]) if self.data.volume[0] else 0)
        if len(self) < self.params.slow_period + self.params.rumi_window:
            return
        if not self.position and self.rumi[0] > 0 and self.rumi[-1] <= 0:
            size = self._position_size()
            if size > 0:
                self.buy(size=size)
                self.entry_price = float(self.data.close[0])
        elif self.position:
            if (
                self.data.close[0] <= self.entry_price * (1 - self.params.trailing_percent)
                or self.rumi[0] < 0
                and self.rumi[-1] >= 0
            ):
                self.close()

    def get_indicators(self) -> dict[str, list]:
        return {
            "dates": self._ind_dates,
            "close": self._ind_close,
            "rumi": self._ind_rumi,
            "atr": self._ind_atr,
            "volume": self._ind_volume,
        }
