# name: alpha002
# label: Alpha#2 - 均线偏离
# category: 趋势
# description: 收盘价相对 5 日均线的偏离度
# formula: (-1 * correlation(rank(delta(log(volume), 2)), rank(((close - open) / open)), 6))
# code_type: Python
# implemented: true

"""Alpha#2: 价格趋势（5日均线偏离度）"""

import pandas as pd

from backend.src.apps.strategies.infrastructure.factor_engine.generate import FactorBase


class Alpha002Factor(FactorBase):
    name = "alpha002"
    description = "收盘价相对 5 日均线的偏离度"
    category = "趋势"

    def compute(self, df: pd.DataFrame) -> pd.Series:
        ma5 = df["close"].rolling(5).mean()
        return (df["close"] - ma5) / ma5
