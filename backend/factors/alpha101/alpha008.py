# name: alpha008
# label: Alpha#8 - RSI
# category: 震荡
# description: 基于 14 日窗口的 RSI 强弱指标
# formula: (-1 * rank(((sum(open, 5) * sum(returns, 5)) - delay((sum(open, 5) * sum(returns, 5)),10))))
# code_type: Python
# implemented: true

"""Alpha#8: RSI（14日）"""

import numpy as np
import pandas as pd

from backend.src.apps.strategies.infrastructure.factor_engine.generate import FactorBase


class Alpha008Factor(FactorBase):
    name = "alpha008"
    description = "基于 14 日窗口的 RSI 强弱指标"
    category = "震荡"

    def compute(self, df: pd.DataFrame) -> pd.Series:
        delta = df["close"].diff()
        gain = delta.clip(lower=0).rolling(14).mean()
        loss = (-delta.clip(upper=0)).rolling(14).mean()
        rs = gain / loss.replace(0, np.nan)
        return 100 - 100 / (1 + rs)
