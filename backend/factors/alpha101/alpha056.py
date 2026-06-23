# name: alpha056
# label: ALPHA056
# category: 动量类
# description: WorldQuant Alpha056因子
# formula: (RANK((OPEN - TSMIN(OPEN, 12))) < RANK((RANK(CORR(SUM(((HIGH + LOW) / 2), 19),SUM(MEAN(VOLUME,40), 19), 13))^5)))
# code_type: Python
# implemented: true

"""ALPHA056: WorldQuant Alpha056因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha056Factor(FactorBase):
    name = "alpha056"
    description = "WorldQuant Alpha056因子"
    category = "动量类"

    _engine = None

    @classmethod
    def _get_engine(cls):
        if cls._engine is None:
            cls._engine = FormulaEngine()
        return cls._engine

    def compute(self, df: pd.DataFrame) -> pd.Series:
        engine = self._get_engine()
        return engine.eval(
            df,
            "(RANK((OPEN - TSMIN(OPEN, 12))) < RANK((RANK(CORR(SUM(((HIGH + LOW) / 2), 19),SUM(MEAN(VOLUME,40), 19), 13))^5)))",
            factor_name="alpha056",
        )
