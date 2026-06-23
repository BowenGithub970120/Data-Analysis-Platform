"""布林带策略。"""

import backtrader as bt

from .base import BaseStrategy


class BollingerBandStrategy(BaseStrategy):
    params = (
        ("period", 20),
        ("devfactor", 2.0),
    )

    def __init__(self):
        super().__init__()
        self.boll = bt.indicators.BollingerBands(
            self.data.close, period=self.params.period, devfactor=self.params.devfactor
        )
        self.boll_top = self.boll.lines.top
        self.boll_mid = self.boll.lines.mid
        self.boll_bot = self.boll.lines.bot
        self._last_buy_price = 0
        self._ind_dates: list[str] = []
        self._ind_close: list[float] = []
        self._ind_boll_upper: list[float | None] = []
        self._ind_boll_mid: list[float | None] = []
        self._ind_boll_lower: list[float | None] = []
        self._ind_volume: list[float] = []

    def next(self):
        super().next()
        self._ind_dates.append(self.datas[0].datetime.date(0).strftime("%Y-%m-%d"))
        self._ind_close.append(float(self.data.close[0]))
        self._ind_boll_upper.append(float(self.boll_top[0]) if len(self) >= self.params.period else None)
        self._ind_boll_mid.append(float(self.boll_mid[0]) if len(self) >= self.params.period else None)
        self._ind_boll_lower.append(float(self.boll_bot[0]) if len(self) >= self.params.period else None)
        self._ind_volume.append(float(self.data.volume[0]) if self.data.volume[0] else 0)
        if not self.position and self.data.close[0] <= self.boll_bot[0]:
            self.buy()
            self._last_buy_price = float(self.data.close[0])
        elif self.position and self.data.close[0] >= self.boll_top[0]:
            self.close()

    def get_indicators(self) -> dict[str, list]:
        return {
            "dates": self._ind_dates,
            "close": self._ind_close,
            "boll_upper": self._ind_boll_upper,
            "boll_mid": self._ind_boll_mid,
            "boll_lower": self._ind_boll_lower,
            "volume": self._ind_volume,
        }
