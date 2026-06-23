# name: alpha112
# label: ALPHA112
# category: 量价类
# description: 结合成交量和价格的因子
# formula: -1 * RANK(CORR(RANK(CLOSE), RANK(VOLUME)), 10))
# code_type: Python
# implemented: true

"""ALPHA112: 结合成交量和价格的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha112Factor(FactorBase):
    name = "alpha112"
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
        return engine.eval(df, "-1 * RANK(CORR(RANK(CLOSE), RANK(VOLUME)), 10))", factor_name="alpha112")
