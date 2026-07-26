# name: momentum_5d
# label: 5日动量
# category: momentum
# description: 5日价格动量因子，反映中期价格变化趋势
# formula: (CLOSE - REF(CLOSE, 5)) / REF(CLOSE, 5)
# code_type: Python
# implemented: true

"""5日动量因子"""

import pandas as pd

from backend.src.apps.strategies.infrastructure.factor_engine.generate import FactorBase


class Momentum5dFactor(FactorBase):
    name = "momentum_5d"
    description = "5日价格动量因子"
    category = "momentum"

    def compute(self, df: pd.DataFrame) -> pd.Series:
        close = df["close"]
        prev_close = close.shift(5)
        return (close - prev_close) / prev_close.replace(0, float("nan"))
