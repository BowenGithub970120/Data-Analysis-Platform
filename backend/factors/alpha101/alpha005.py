# name: alpha005
# label: Alpha#5 - 开收比
# category: 日内
# description: 开盘到收盘的日内收益率
# formula: (rank((open - (sum(vwap, 10) / 10))) * (-1 * abs(rank((close - vwap)))))
# code_type: Python
# implemented: true

"""Alpha#5: 开盘收益率"""

import pandas as pd

from backend.src.apps.strategies.infrastructure.factor_engine.generate import FactorBase


class Alpha005Factor(FactorBase):
    name = "alpha005"
    description = "开盘到收盘的日内收益率"
    category = "日内"

    def compute(self, df: pd.DataFrame) -> pd.Series:
        return (df["close"] - df["open"]) / df["open"]
