# name: alpha151
# label: ALPHA151
# category: 波动率类
# description: 基于价格波动率的因子
# formula: SMA(CLOSE-DELAY(CLOSE,20),20,1)
# code_type: Python
# implemented: true

"""ALPHA151: 基于价格波动率的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha151Factor(FactorBase):
    name = "alpha151"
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
        return engine.eval(df, "SMA(CLOSE-DELAY(CLOSE,20),20,1)", factor_name="alpha151")
