# name: alpha007
# label: Alpha#7 - 波动率
# category: 风险
# description: 历史收益率滚动标准差的年化结果
# formula: ((adv20 < volume) ? ((-1 * ts_rank(abs(delta(close, 7)), 60)) * sign(delta(close, 7))) : (-1* 1))
# code_type: Python
# implemented: true

"""Alpha#7: 波动率（20日标准差，年化）"""

import numpy as np
import pandas as pd

from backend.src.apps.strategies.infrastructure.factor_engine.generate import FactorBase


class Alpha007Factor(FactorBase):
    name = "alpha007"
    description = "历史收益率滚动标准差的年化结果"
    category = "风险"

    def compute(self, df: pd.DataFrame) -> pd.Series:
        return df["close"].pct_change().rolling(20).std() * np.sqrt(252)
