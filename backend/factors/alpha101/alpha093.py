# name: alpha093
# label: ALPHA093
# category: 动量类
# description: WorldQuant Alpha093因子
# formula: SUM((OPEN>=DELAY(OPEN,1)?0:MAX((OPEN-LOW),(OPEN-DELAY(OPEN,1)))),20)
# code_type: Python
# implemented: true

"""ALPHA093: WorldQuant Alpha093因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha093Factor(FactorBase):
    name = "alpha093"
    description = "WorldQuant Alpha093因子"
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
            df, "SUM(IF(OPEN>=DELAY(OPEN,1), 0, MAX((OPEN-LOW),(OPEN-DELAY(OPEN,1)))),20)", factor_name="alpha093"
        )
