# name: alpha154
# label: ALPHA154
# category: 波动率类
# description: 基于价格波动率的因子
# formula: (((VWAP - MIN(VWAP, 16))) < (CORR(VWAP, MEAN(VOLUME,180), 18)))
# code_type: Python
# implemented: true

"""ALPHA154: 基于价格波动率的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha154Factor(FactorBase):
    name = "alpha154"
    description = "基于价格波动率的因子"
    category = "波动率类"

    _engine = None

    @classmethod
    def _get_engine(cls):
        if cls._engine is None:
            cls._engine = FormulaEngine()
        return cls._engine

    def compute(self, df: pd.DataFrame) -> pd.Series:
        engine = self._get_engine()
        return engine.eval(
            df, "(((VWAP - MIN(VWAP, 16))) < (CORR(VWAP, MEAN(VOLUME,180), 18)))", factor_name="alpha154"
        )
