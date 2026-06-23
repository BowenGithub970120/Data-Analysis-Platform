# name: alpha033
# label: ALPHA033
# category: 动量类
# description: 基于价格动量的因子
# formula: rank((-1 * ((1 - (open / close))^1)))
# code_type: Python
# implemented: true

"""ALPHA033: 基于价格动量的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha033Factor(FactorBase):
    name = "alpha033"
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
        return engine.eval(df, "rank((-1 * ((1 - (open / close))^1)))", factor_name="alpha033")
