# name: alpha144
# label: ALPHA144
# category: 趋势类
# description: 识别价格趋势的因子
# formula: RANK(CORR(RANK(VOLUME), RANK(CLOSE)), 10)) * -1
# code_type: Python
# implemented: true

"""ALPHA144: 识别价格趋势的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha144Factor(FactorBase):
    name = "alpha144"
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
        return engine.eval(df, "RANK(CORR(RANK(VOLUME), RANK(CLOSE)), 10)) * -1", factor_name="alpha144")
