# name: alpha142
# label: ALPHA142
# category: 趋势类
# description: 识别价格趋势的因子
# formula: RANK((HIGH - LOW) / VOLUME)
# code_type: Python
# implemented: true

"""ALPHA142: 识别价格趋势的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha142Factor(FactorBase):
    name = "alpha142"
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
        return engine.eval(df, "RANK((HIGH - LOW) / VOLUME)", factor_name="alpha142")
