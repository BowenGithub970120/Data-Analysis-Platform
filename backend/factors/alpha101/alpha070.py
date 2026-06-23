# name: alpha070
# label: ALPHA070
# category: 波动率类
# description: WorldQuant Alpha070因子
# formula: STD(AMOUNT,6)
# code_type: Python
# implemented: true

"""ALPHA070: WorldQuant Alpha070因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha070Factor(FactorBase):
    name = "alpha070"
    description = "WorldQuant Alpha070因子"
    category = "波动率类"

    _engine = None

    @classmethod
    def _get_engine(cls):
        if cls._engine is None:
            cls._engine = FormulaEngine()
        return cls._engine

    def compute(self, df: pd.DataFrame) -> pd.Series:
        engine = self._get_engine()
        return engine.eval(df, "STD(AMOUNT,6)", factor_name="alpha070")
