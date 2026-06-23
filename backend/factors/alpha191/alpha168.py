# name: alpha168
# label: ALPHA168
# category: 波动率类
# description: 基于价格波动率的因子
# formula: (-1*VOLUME/MEAN(VOLUME,20))
# code_type: Python
# implemented: true

"""ALPHA168: 基于价格波动率的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha168Factor(FactorBase):
    name = "alpha168"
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
        return engine.eval(df, "(-1*VOLUME/MEAN(VOLUME,20))", factor_name="alpha168")
