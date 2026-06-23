# name: alpha032
# label: ALPHA032
# category: 动量类
# description: 基于价格动量的因子
# formula: (scale(((sum(close, 7) / 7) - close)) + (20 * scale(correlation(vwap, delay(close, 5),230))))
# code_type: Python
# implemented: true

"""ALPHA032: 基于价格动量的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha032Factor(FactorBase):
    name = "alpha032"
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
            "(scale(((sum(close, 7) / 7) - close)) + (20 * scale(correlation(vwap, delay(close, 5),230))))",
            factor_name="alpha032",
        )
