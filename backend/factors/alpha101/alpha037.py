# name: alpha037
# label: ALPHA037
# category: 动量类
# description: 基于价格动量的因子
# formula: (rank(correlation(delay((open - close), 1), close, 200)) + rank((open - close)))
# code_type: Python
# implemented: true

"""ALPHA037: 基于价格动量的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha037Factor(FactorBase):
    name = "alpha037"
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
            "(rank(correlation(delay((open - close), 1), close, 200)) + rank((open - close)))",
            factor_name="alpha037",
        )
