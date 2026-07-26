# name: volatility_20d
# label: 20日波动率
# category: volatility
# description: 20日收益率标准差，衡量价格波动幅度
# formula: STD(RETURNS, 20)
# code_type: Python
# implemented: true

"""20日波动率因子"""

import pandas as pd

from backend.src.apps.strategies.infrastructure.factor_engine.generate import FactorBase


class Volatility20dFactor(FactorBase):
    name = "volatility_20d"
    description = "20日收益率标准差"
    category = "volatility"

    def compute(self, df: pd.DataFrame) -> pd.Series:
        returns = df["close"].pct_change()
        return returns.rolling(window=20).std()
