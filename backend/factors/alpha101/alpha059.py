# name: alpha059
# label: ALPHA059
# category: 动量类
# description: WorldQuant Alpha059因子
# formula: SUM((CLOSE=DELAY(CLOSE,1)?0:CLOSE-(CLOSE>DELAY(CLOSE,1)?MIN(LOW,DELAY(CLOSE,1)):MAX(HIGH,DELAY(CLOSE,1)))),20)
# code_type: Python
# implemented: true

"""ALPHA059: WorldQuant Alpha059因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha059Factor(FactorBase):
    name = "alpha059"
    description = "WorldQuant Alpha059因子"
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
            "SUM(IF(CLOSE=DELAY(CLOSE,1), 0, CLOSE-IF(CLOSE>DELAY(CLOSE,1), MIN(LOW,DELAY(CLOSE,1)), MAX(HIGH,DELAY(CLOSE,1)))),20)",
            factor_name="alpha059",
        )
