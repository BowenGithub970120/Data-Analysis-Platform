"""R-Breaker 策略。"""

from datetime import time
from typing import Any

import backtrader as bt

from .base import BaseStrategy


class RBreakerStrategy(BaseStrategy):
    params = (
        ("observe_percent", 0.35),
        ("reverse_percent", 0.07),
        ("break_percent", 0.25),
        ("atr_period", 14),
        ("atr_mult_stoploss", 1.5),
        ("atr_mult_takeprofit", 3.0),
        ("reference_period", "1d"),
        ("trade_start_time", "09:30"),
        ("force_close_time", "14:55"),
    )

    def __init__(self):
        super().__init__()
        self.reference_data = self.datas[1] if len(self.datas) > 1 else self.datas[0]
        self.atr = bt.indicators.ATR(self.data, period=self.params.atr_period)
        self.prev_high = None
        self.prev_low = None
        self.prev_close = None
        self.entry_price = 0.0
        self.entry_direction = 0
        self._ind_dates: list[str] = []
        self._ind_close: list[float] = []
        self._ind_buy_setup: list[float | None] = []
        self._ind_sell_setup: list[float | None] = []
        self._ind_buy_enter: list[float | None] = []
        self._ind_sell_enter: list[float | None] = []
        self._ind_atr: list[float | None] = []
        self._ind_volume: list[float] = []

    @staticmethod
    def _parse_time(value: str) -> time:
        hour, minute = value.split(":")[:2]
        return time(int(hour), int(minute))

    def _update_reference_levels(self):
        if len(self.reference_data) < 2:
            return
        self.prev_high = float(self.reference_data.high[-1])
        self.prev_low = float(self.reference_data.low[-1])
        self.prev_close = float(self.reference_data.close[-1])

    def _compute_levels(self) -> dict[str, float] | None:
        if self.prev_high is None or self.prev_low is None or self.prev_close is None:
            return None
        h, low, c = self.prev_high, self.prev_low, self.prev_close
        observe = self.params.observe_percent
        reverse = self.params.reverse_percent
        breakout = self.params.break_percent
        buy_setup = h + observe * (c - low)
        sell_setup = low - observe * (h - c)
        buy_enter = (1 + reverse) / 2 * (h + c) - reverse * low
        sell_enter = (1 + reverse) / 2 * (low + c) - reverse * h
        buy_break = buy_setup + breakout * (buy_setup - sell_setup)
        sell_break = sell_setup - breakout * (buy_setup - sell_setup)
        return {
            "buy_setup": buy_setup,
            "sell_setup": sell_setup,
            "buy_enter": buy_enter,
            "sell_enter": sell_enter,
            "buy_break": buy_break,
            "sell_break": sell_break,
        }

    def next(self):
        super().next()
        self._update_reference_levels()
        levels = self._compute_levels()
        dt = self.datas[0].datetime.datetime(0)
        current_time = dt.time()
        self._ind_dates.append(dt.strftime("%Y-%m-%d"))
        self._ind_close.append(float(self.data.close[0]))
        self._ind_buy_setup.append(levels["buy_setup"] if levels else None)
        self._ind_sell_setup.append(levels["sell_setup"] if levels else None)
        self._ind_buy_enter.append(levels["buy_enter"] if levels else None)
        self._ind_sell_enter.append(levels["sell_enter"] if levels else None)
        self._ind_atr.append(float(self.atr[0]) if len(self) >= self.params.atr_period else None)
        self._ind_volume.append(float(self.data.volume[0]) if self.data.volume[0] else 0)
        if not levels:
            return
        start_time = self._parse_time(self.params.trade_start_time)
        force_close_time = self._parse_time(self.params.force_close_time)
        current_high = float(self.data.high[0])
        current_low = float(self.data.low[0])
        current_close = float(self.data.close[0])
        if current_time >= force_close_time and self.position:
            self.close()
            self.entry_direction = 0
            return
        if current_time < start_time or current_time > force_close_time:
            return
        if self.position:
            stop_loss = self.params.atr_mult_stoploss * float(self.atr[0])
            take_profit = self.params.atr_mult_takeprofit * float(self.atr[0])
            if self.entry_direction > 0:
                if current_close <= self.entry_price - stop_loss or current_close >= self.entry_price + take_profit:
                    self.close()
                    self.entry_direction = 0
            elif self.entry_direction < 0:  # noqa: SIM102
                if current_close >= self.entry_price + stop_loss or current_close <= self.entry_price - take_profit:
                    self.close()
                    self.entry_direction = 0
            return
        if current_high > levels["buy_break"]:
            self.buy()
            self.entry_price = current_close
            self.entry_direction = 1
        elif current_low < levels["sell_break"]:
            self.sell()
            self.entry_price = current_close
            self.entry_direction = -1
        elif current_low < levels["buy_setup"] and current_close > levels["buy_enter"]:
            self.buy()
            self.entry_price = current_close
            self.entry_direction = 1
        elif current_high > levels["sell_setup"] and current_close < levels["sell_enter"]:
            self.sell()
            self.entry_price = current_close
            self.entry_direction = -1

    def get_indicators(self) -> dict[str, list]:
        return {
            "dates": self._ind_dates,
            "close": self._ind_close,
            "rbreaker_buy_setup": self._ind_buy_setup,
            "rbreaker_sell_setup": self._ind_sell_setup,
            "rbreaker_buy_enter": self._ind_buy_enter,
            "rbreaker_sell_enter": self._ind_sell_enter,
            "atr": self._ind_atr,
            "volume": self._ind_volume,
        }

    def get_meta(self) -> dict[str, Any]:
        return {
            "strategy": "RBreaker",
            "reference_period": self.params.reference_period,
            "has_reference_feed": len(self.datas) > 1,
            "trade_window": f"{self.params.trade_start_time}-{self.params.force_close_time}",
        }
