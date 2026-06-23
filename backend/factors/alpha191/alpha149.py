# name: alpha149
# label: ALPHA149
# category: 趋势类
# description: 识别价格趋势的因子
# formula: RANK(DELTA((CLOSE - OPEN), 1))
# code_type: Python
# implemented: true

"""ALPHA149: 识别价格趋势的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha149Factor(FactorBase):
    name = "alpha149"
    description = "识别价格趋势的因子"
    category = "趋势类"

    _engine = None

    @classmethod
    def _get_engine(cls):
        if cls._engine is None:
            cls._engine = FormulaEngine()
        return cls._engine

    def compute(self, df: pd.DataFrame) -> pd.Series:
        engine = self._get_engine()
        return engine.eval(df, "RANK(DELTA((CLOSE - OPEN), 1))", factor_name="alpha149")
