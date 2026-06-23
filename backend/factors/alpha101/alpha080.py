# name: alpha080
# label: ALPHA080
# category: 量价类
# description: WorldQuant Alpha080因子
# formula: (VOLUME-DELAY(VOLUME,5))/DELAY(VOLUME,5)*100
# code_type: Python
# implemented: true

"""ALPHA080: WorldQuant Alpha080因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha080Factor(FactorBase):
    name = "alpha080"
    description = "WorldQuant Alpha080因子"
    category = "量价类"

    _engine = None

    @classmethod
    def _get_engine(cls):
        if cls._engine is None:
            cls._engine = FormulaEngine()
        return cls._engine

    def compute(self, df: pd.DataFrame) -> pd.Series:
        engine = self._get_engine()
        return engine.eval(df, "(VOLUME-DELAY(VOLUME,5))/DELAY(VOLUME,5)*100", factor_name="alpha080")
