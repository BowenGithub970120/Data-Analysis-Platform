# name: alpha009
# label: Alpha#9 - MACD信号
# category: 趋势
# description: MACD 与 signal 的差值序列
# formula: ((ts_min(delta(close,1), 5) > 0) ? delta(close, 1) : ((ts_max(delta(close,1), 5) < 0) ? delta(close, 1) : (-1 * delta(close, 1))))
# code_type: Python
# implemented: true

"""Alpha#9: MACD信号（12-26-9）"""

import pandas as pd

from backend.src.apps.strategies.infrastructure.factor_engine.generate import FactorBase


class Alpha009Factor(FactorBase):
    name = "alpha009"
    description = "MACD 与 signal 的差值序列"
    category = "趋势"

    def compute(self, df: pd.DataFrame) -> pd.Series:
        ema12 = df["close"].ewm(span=12).mean()
        ema26 = df["close"].ewm(span=26).mean()
        macd = ema12 - ema26
        signal = macd.ewm(span=9).mean()
        return macd - signal
