# name: alpha042
# label: ALPHA042
# category: 动量类
# description: 基于价格动量的因子
# formula: (rank((vwap - close)) / rank((vwap + close)))
# code_type: Python
# implemented: true

"""ALPHA042: 基于价格动量的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha042Factor(FactorBase):
    name = "alpha042"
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
        return engine.eval(df, "(rank((vwap - close)) / rank((vwap + close)))", factor_name="alpha042")
