# name: alpha164
# label: ALPHA164
# category: 波动率类
# description: 基于价格波动率的因子
# formula: SMA(( ((CLOSE>DELAY(CLOSE,1))?1/(CLOSE-DELAY(CLOSE,1)):1) - MIN( ((CLOSE>DELAY(CLOSE,1))?1/(CLOSE-DELAY(CLOSE,1)):1) ,12) )/(HIGH-LOW)*100,13,2)
# code_type: Python
# implemented: true

"""ALPHA164: 基于价格波动率的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha164Factor(FactorBase):
    name = "alpha164"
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
        return engine.eval(
            df,
            "SMA(( IF((CLOSE>DELAY(CLOSE,1)), 1/(CLOSE-DELAY(CLOSE,1)), 1) - MIN( IF((CLOSE>DELAY(CLOSE,1)), 1/(CLOSE-DELAY(CLOSE,1)), 1) ,12) )/(HIGH-LOW)*100,13,2)",
            factor_name="alpha164",
        )
