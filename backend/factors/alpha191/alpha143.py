# name: alpha143
# label: ALPHA143
# category: 趋势类
# description: 识别价格趋势的因子
# formula: RANK(CLOSE / DELAY(CLOSE, 1) - 1)
# code_type: Python
# implemented: true

"""ALPHA143: 识别价格趋势的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha143Factor(FactorBase):
    name = "alpha143"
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
        return engine.eval(df, "RANK(CLOSE / DELAY(CLOSE, 1) - 1)", factor_name="alpha143")
