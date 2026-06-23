# name: alpha113
# label: ALPHA113
# category: 量价类
# description: 结合成交量和价格的因子
# formula: RANK(CORR(RANK(LOW), RANK(VOLUME)), 10))
# code_type: Python
# implemented: true

"""ALPHA113: 结合成交量和价格的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha113Factor(FactorBase):
    name = "alpha113"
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
        return engine.eval(df, "RANK(CORR(RANK(LOW), RANK(VOLUME)), 10))", factor_name="alpha113")
