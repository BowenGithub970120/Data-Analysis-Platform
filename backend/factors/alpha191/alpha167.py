# name: alpha167
# label: ALPHA167
# category: 波动率类
# description: 基于价格波动率的因子
# formula: SUM((CLOSE-DELAY(CLOSE,1)>0?CLOSE-DELAY(CLOSE,1):0),12)
# code_type: Python
# implemented: true

"""ALPHA167: 基于价格波动率的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha167Factor(FactorBase):
    name = "alpha167"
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
        return engine.eval(df, "SUM(IF(CLOSE-DELAY(CLOSE,1)>0, CLOSE-DELAY(CLOSE,1), 0),12)", factor_name="alpha167")
