# name: alpha110
# label: ALPHA110
# category: 动量类
# description: 基于价格动量的因子
# formula: RANK(CORR(RANK(VOLUME), RANK(LOW)), 10))
# code_type: Python
# implemented: true

"""ALPHA110: 基于价格动量的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha110Factor(FactorBase):
    name = "alpha110"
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
        return engine.eval(df, "RANK(CORR(RANK(VOLUME), RANK(LOW)), 10))", factor_name="alpha110")
