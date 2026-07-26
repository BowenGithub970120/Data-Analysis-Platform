# name: alpha004
# label: Alpha#4 - 振幅
# category: 波动
# description: 高低价振幅相对收盘价的比例
# formula: (-1 * Ts_Rank(rank(low), 9))
# code_type: Python
# implemented: true

"""Alpha#4: 高低价振幅"""

import pandas as pd

from backend.src.apps.strategies.infrastructure.factor_engine.generate import FactorBase


class Alpha004Factor(FactorBase):
    name = "alpha004"
    description = "高低价振幅相对收盘价的比例"
    category = "波动"

    def compute(self, df: pd.DataFrame) -> pd.Series:
        return (df["high"] - df["low"]) / df["close"]
