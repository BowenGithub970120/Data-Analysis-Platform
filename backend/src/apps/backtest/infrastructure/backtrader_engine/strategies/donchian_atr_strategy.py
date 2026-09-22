"""唐奇安 ATR 策略。"""

import backtrader as bt

from .base import BaseStrategy


class DonchianATRStrategy(BaseStrategy):
    params = (
        ("entry_period", 20),
        ("exit_period", 10),
        ("atr_period", 14),
        ("risk_pct", 0.01),
        ("max_pyramids", 4),
    )

    def __init__(self):
        super().__init__()
        self.donchian_hi = bt.indicators.Highest(self.data.high(-1), period=self.params.entry_period)
        self.donchian_lo = bt.indicators.Lowest(self.data.low(-1), period=self.params.exit_period)
        self.atr = bt.indicators.ATR(self.data, period=self.params.atr_period)
        self.buy_count = 0
        self.last_buy_price = 0.0
        self._ind_dates: list[str] = []
        self._ind_close: list[float] = []
        self._ind_upper: list[float | None] = []
        self._ind_lower: list[float | None] = []
        self._ind_atr: list[float | None] = []
        self._ind_volume: list[float] = []

    def _calc_size(self) -> int:
        atr_value = float(self.atr[0]) if self.atr[0] else 0
        if atr_value <= 0:
            return 0
        risk_amount = self.broker.getvalue() * self.params.risk_pct
        return max(int(risk_amount / atr_value), 0)

    def next(self):
        super().next()
        self._ind_dates.append(self.datas[0].datetime.date(0).strftime("%Y-%m-%d"))
        self._ind_close.append(float(self.data.close[0]))
        self._ind_upper.append(float(self.donchian_hi[0]) if len(self) > self.params.entry_period else None)
        self._ind_lower.append(float(self.donchian_lo[0]) if len(self) > self.params.exit_period else None)
        self._ind_atr.append(float(self.atr[0]) if len(self) > self.params.atr_period else None)
        self._ind_volume.append(float(self.data.volume[0]) if self.data.volume[0] else 0)
        if not self.position and self.data.close[0] > self.donchian_hi[0]:
            size = self._calc_size()
            if size > 0:
                self.buy(size=size)
                self.buy_count = 1
                self.last_buy_price = float(self.data.close[0])
        elif self.position:
            if self.data.close[0] < self.donchian_lo[0]:
                self.close()
                self.buy_count = 0
            elif (
                self.buy_count < self.params.max_pyramids
                and self.data.close[0] > self.last_buy_price + 0.5 * self.atr[0]
            ):
                size = self._calc_size()
                if size > 0:
                    self.buy(size=size)
                    self.buy_count += 1
                    self.last_buy_price = float(self.data.close[0])

    def get_indicators(self) -> dict[str, list]:
        return {
            "dates": self._ind_dates,
            "close": self._ind_close,
            "donchian_upper": self._ind_upper,
            "donchian_lower": self._ind_lower,
            "atr": self._ind_atr,
            "volume": self._ind_volume,
        }
