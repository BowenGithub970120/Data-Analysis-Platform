# name: alpha003
# label: Alpha#3 - 量比
# category: 量价
# description: 成交量相对短期均量的放大比例
# formula: (-1 * correlation(rank(open), rank(volume), 10))
# code_type: Python
# implemented: true

"""Alpha#3: 成交量动量比"""

import pandas as pd

from backend.src.apps.strategies.infrastructure.factor_engine.generate import FactorBase


class Alpha003Factor(FactorBase):
    name = "alpha003"
    description = "成交量相对短期均量的放大比例"
    category = "量价"

    def compute(self, df: pd.DataFrame) -> pd.Series:
        vol_ma5 = df["volume"].rolling(5).mean()
        return df["volume"] / vol_ma5 - 1
