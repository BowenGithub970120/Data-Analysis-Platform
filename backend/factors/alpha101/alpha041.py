# name: alpha041
# label: ALPHA041
# category: 动量类
# description: 基于价格动量的因子
# formula: (((high * low)^0.5) - vwap)
# code_type: Python
# implemented: true

"""ALPHA041: 基于价格动量的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha041Factor(FactorBase):
    name = "alpha041"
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
        return engine.eval(df, "(((high * low)^0.5) - vwap)", factor_name="alpha041")
