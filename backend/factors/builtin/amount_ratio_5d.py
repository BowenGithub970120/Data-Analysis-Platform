# name: amount_ratio_5d
# label: 5日成交额比
# category: volume
# description: 当日成交额与5日均值之比，反映资金活跃度
# formula: AMOUNT / MA(AMOUNT, 5)
# code_type: Python
# implemented: true

"""5日成交额比因子"""

import pandas as pd

from backend.src.apps.strategies.infrastructure.factor_engine.generate import FactorBase


class AmountRatioFactor(FactorBase):
    name = "amount_ratio_5d"
    description = "5日成交额比因子"
    category = "volume"

    def compute(self, df: pd.DataFrame) -> pd.Series:
        amount = df.get("amount", df.get("vol", df.get("volume", pd.Series(0, index=df.index))))
        if isinstance(amount, (int, float)):
            amount = pd.Series(amount, index=df.index)
        avg = amount.rolling(window=5).mean()
        return amount / avg.replace(0, float("nan"))
