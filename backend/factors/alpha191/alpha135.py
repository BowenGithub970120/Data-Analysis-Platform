# name: alpha135
# label: ALPHA135
# category: 趋势类
# description: 识别价格趋势的因子
# formula: RANK(TS_MAX(CLOSE, 10) - CLOSE)
# code_type: Python
# implemented: true

"""ALPHA135: 识别价格趋势的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha135Factor(FactorBase):
    name = "alpha135"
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
        return engine.eval(df, "RANK(TS_MAX(CLOSE, 10) - CLOSE)", factor_name="alpha135")
