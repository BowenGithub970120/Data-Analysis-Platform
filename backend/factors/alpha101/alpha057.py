# name: alpha057
# label: ALPHA057
# category: 动量类
# description: 基于价格动量的因子
# formula: (0 - (1 * ((close - vwap) / decay_linear(rank(ts_argmax(close, 30)), 2))))
# code_type: Python
# implemented: true

"""ALPHA057: 基于价格动量的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha057Factor(FactorBase):
    name = "alpha057"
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
            df, "(0 - (1 * ((close - vwap) / decay_linear(rank(ts_argmax(close, 30)), 2))))", factor_name="alpha057"
        )
