# name: alpha090
# label: ALPHA090
# category: 量价类
# description: WorldQuant Alpha090因子
# formula: (RANK(CORR(RANK(VWAP), RANK(VOLUME), 5)) * -1)
# code_type: Python
# implemented: true

"""ALPHA090: WorldQuant Alpha090因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha090Factor(FactorBase):
    name = "alpha090"
    description = "WorldQuant Alpha090因子"
    category = "量价类"

    _engine = None

    @classmethod
    def _get_engine(cls):
        if cls._engine is None:
            cls._engine = FormulaEngine()
        return cls._engine

    def compute(self, df: pd.DataFrame) -> pd.Series:
        engine = self._get_engine()
        return engine.eval(df, "(RANK(CORR(RANK(VWAP), RANK(VOLUME), 5)) * -1)", factor_name="alpha090")
