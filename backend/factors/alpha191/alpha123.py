# name: alpha123
# label: ALPHA123
# category: 量价类
# description: 结合成交量和价格的因子
# formula: RANK(HIGH - LOW)
# code_type: Python
# implemented: true

"""ALPHA123: 结合成交量和价格的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha123Factor(FactorBase):
    name = "alpha123"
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
        return engine.eval(df, "RANK(HIGH - LOW)", factor_name="alpha123")
