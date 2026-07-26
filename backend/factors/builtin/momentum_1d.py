# name: momentum_1d
# label: 1日动量
# category: momentum
# description: 1日价格动量因子，反映短期价格变化趋势
# formula: (CLOSE - REF(CLOSE, 1)) / REF(CLOSE, 1)
# code_type: Python
# implemented: true

"""1日动量因子"""

import pandas as pd

from backend.src.apps.strategies.infrastructure.factor_engine.generate import FactorBase


class Momentum1dFactor(FactorBase):
    name = "momentum_1d"
    description = "1日价格动量因子"
    category = "momentum"

    def compute(self, df: pd.DataFrame) -> pd.Series:
        close = df["close"]
        prev_close = close.shift(1)
        return (close - prev_close) / prev_close.replace(0, float("nan"))
