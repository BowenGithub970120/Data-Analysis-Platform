# name: alpha130
# label: ALPHA130
# category: 量价类
# description: 结合成交量和价格的因子
# formula: RANK((CLOSE - OPEN) / ((HIGH - LOW) + 0.001)) * RANK(VOLUME)
# code_type: Python
# implemented: true

"""ALPHA130: 结合成交量和价格的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha130Factor(FactorBase):
    name = "alpha130"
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
        return engine.eval(df, "RANK((CLOSE - OPEN) / ((HIGH - LOW) + 0.001)) * RANK(VOLUME)", factor_name="alpha130")
