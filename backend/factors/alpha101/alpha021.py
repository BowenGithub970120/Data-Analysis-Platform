# name: alpha021
# label: ALPHA021
# category: 动量类
# description: 基于价格动量的因子
# formula: ((((sum(close, 8) / 8) + stddev(close, 8)) < (sum(close, 2) / 2)) ? (-1 * 1) : (((sum(close,2) / 2) < ((sum(close, 8) / 8) - stddev(close, 8))) ? 1 : (((1 < (volume / adv20)) || ((volume /adv20) == 1)) ? 1 : (-1 * 1))))
# code_type: Python
# implemented: true

"""ALPHA021: 基于价格动量的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha021Factor(FactorBase):
    name = "alpha021"
    description = "基于价格动量的因子"
    category = "动量类"

    _engine = None

    @classmethod
    def _get_engine(cls):
        if cls._engine is None:
            cls._engine = FormulaEngine()
        return cls._engine

    def compute(self, df: pd.DataFrame) -> pd.Series:
        engine = self._get_engine()
        return engine.eval(
            df,
            "IF((((sum(close, 8) / 8) + stddev(close, 8)) < (sum(close, 2) / 2)), (-1 * 1), IF(((sum(close,2) / 2) < ((sum(close, 8) / 8) - stddev(close, 8))), 1, IF((np.logical_or((1 < (volume / adv20)), ((volume /adv20) == 1))), 1, (-1 * 1))))",
            factor_name="alpha021",
        )
