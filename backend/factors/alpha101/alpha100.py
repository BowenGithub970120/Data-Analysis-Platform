# name: alpha100
# label: ALPHA100
# category: 波动率类
# description: WorldQuant Alpha100因子
# formula: Std(self.volume,20)
# code_type: Python
# implemented: true

"""ALPHA100: WorldQuant Alpha100因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha100Factor(FactorBase):
    name = "alpha100"
    description = "WorldQuant Alpha100因子"
    category = "波动率类"

    _engine = None

    @classmethod
    def _get_engine(cls):
        if cls._engine is None:
            cls._engine = FormulaEngine()
        return cls._engine

    def compute(self, df: pd.DataFrame) -> pd.Series:
        engine = self._get_engine()
        return engine.eval(df, "Std(self.volume,20)", factor_name="alpha100")
