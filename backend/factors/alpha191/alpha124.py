# name: alpha124
# label: ALPHA124
# category: 量价类
# description: 结合成交量和价格的因子
# formula: RANK(CLOSE / OPEN - 1)
# code_type: Python
# implemented: true

"""ALPHA124: 结合成交量和价格的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha124Factor(FactorBase):
    name = "alpha124"
    description = "结合成交量和价格的因子"
    category = "量价类"

    _engine = None

    @classmethod
    def _get_engine(cls):
        if cls._engine is None:
            cls._engine = FormulaEngine()
        return cls._engine

    def compute(self, df: pd.DataFrame) -> pd.Series:
        engine = self._get_engine()
        return engine.eval(df, "RANK(CLOSE / OPEN - 1)", factor_name="alpha124")
