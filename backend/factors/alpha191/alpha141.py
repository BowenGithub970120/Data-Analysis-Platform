# name: alpha141
# label: ALPHA141
# category: 趋势类
# description: 识别价格趋势的因子
# formula: RANK(CLOSE - DELAY(CLOSE, 5))
# code_type: Python
# implemented: true

"""ALPHA141: 识别价格趋势的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha141Factor(FactorBase):
    name = "alpha141"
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
        return engine.eval(df, "RANK(CLOSE - DELAY(CLOSE, 5))", factor_name="alpha141")
