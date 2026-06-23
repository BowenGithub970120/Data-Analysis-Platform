# name: alpha115
# label: ALPHA115
# category: 量价类
# description: 结合成交量和价格的因子
# formula: RANK(DELTA(VOLUME, 1))
# code_type: Python
# implemented: true

"""ALPHA115: 结合成交量和价格的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha115Factor(FactorBase):
    name = "alpha115"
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
        return engine.eval(df, "RANK(DELTA(VOLUME, 1))", factor_name="alpha115")
