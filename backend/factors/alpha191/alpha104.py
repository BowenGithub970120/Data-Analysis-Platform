# name: alpha104
# label: ALPHA104
# category: 动量类
# description: 基于价格动量的因子
# formula: -1 * RANK(CORR(RANK(VOLUME), RANK(CLOSE)), 6))
# code_type: Python
# implemented: true

"""ALPHA104: 基于价格动量的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha104Factor(FactorBase):
    name = "alpha104"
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
        return engine.eval(df, "-1 * RANK(CORR(RANK(VOLUME), RANK(CLOSE)), 6))", factor_name="alpha104")
