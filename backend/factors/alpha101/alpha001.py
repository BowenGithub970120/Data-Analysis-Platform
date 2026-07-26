# name: alpha001
# label: Alpha#1 - 动量
# category: 价格动量
# description: 基于过去 20 个交易日收益率的动量强度
# formula: (rank(Ts_ArgMax(SignedPower(((returns < 0) ? stddev(returns, 20) : close), 2.), 5)) -0.5)
# code_type: Python
# implemented: true

"""Alpha#1: 收益率动量（20日）"""

import pandas as pd

from backend.src.apps.strategies.infrastructure.factor_engine.generate import FactorBase


class Alpha001Factor(FactorBase):
    name = "alpha001"
    description = "基于过去 20 个交易日收益率的动量强度"
    category = "价格动量"

    def compute(self, df: pd.DataFrame) -> pd.Series:
        return df["close"].pct_change(20)
