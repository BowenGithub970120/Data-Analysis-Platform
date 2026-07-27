# name: alpha006
# label: Alpha#6 - 价量相关
# category: 量价
# description: 价格与成交量的滚动相关性
# formula: (-1 * correlation(open, volume, 10))
# code_type: Python
# implemented: true

"""Alpha#6: 价量相关系数（10日）"""

import pandas as pd

from backend.src.apps.strategies.infrastructure.factor_engine.generate import FactorBase


class Alpha006Factor(FactorBase):
    name = "alpha006"
    description = "价格与成交量的滚动相关性"
    category = "量价"

    def compute(self, df: pd.DataFrame) -> pd.Series:
        return df["close"].rolling(10).corr(df["volume"])
