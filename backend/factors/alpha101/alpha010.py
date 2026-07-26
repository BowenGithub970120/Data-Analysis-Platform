# name: alpha010
# label: Alpha#10 - 布林带位置
# category: 波动
# description: 价格在布林带上下轨之间的位置
# formula: (rank(max(((vwap - close) / (vwap + close)), -1 * max(abs(delta(close, 1)), abs(delta(close, 2)), abs(delta(close, 3))))))
# code_type: Python
# implemented: true

"""Alpha#10: 布林带位置"""

import pandas as pd

from backend.src.apps.strategies.infrastructure.factor_engine.generate import FactorBase


class Alpha010Factor(FactorBase):
    name = "alpha010"
    description = "价格在布林带上下轨之间的位置"
    category = "波动"

    def compute(self, df: pd.DataFrame) -> pd.Series:
        ma20 = df["close"].rolling(20).mean()
        std20 = df["close"].rolling(20).std()
        upper = ma20 + 2 * std20
        lower = ma20 - 2 * std20
        return (df["close"] - lower) / (upper - lower + 1e-8)
