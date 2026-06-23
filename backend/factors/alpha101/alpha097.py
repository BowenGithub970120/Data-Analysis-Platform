# name: alpha097
# label: ALPHA097
# category: 波动率类
# description: WorldQuant Alpha097因子
# formula: STD(VOLUME,10)
# code_type: Python
# implemented: true

"""ALPHA097: WorldQuant Alpha097因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha097Factor(FactorBase):
    name = "alpha097"
    description = "WorldQuant Alpha097因子"
    category = "波动率类"

    _engine = None

    @classmethod
    def _get_engine(cls):
        if cls._engine is None:
            cls._engine = FormulaEngine()
        return cls._engine

    def compute(self, df: pd.DataFrame) -> pd.Series:
        engine = self._get_engine()
        return engine.eval(df, "STD(VOLUME,10)", factor_name="alpha097")
