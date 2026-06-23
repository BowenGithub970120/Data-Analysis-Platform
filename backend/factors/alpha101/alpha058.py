# name: alpha058
# label: ALPHA058
# category: 动量类
# description: WorldQuant Alpha058因子
# formula: COUNT(CLOSE>DELAY(CLOSE,1),20)/20*100
# code_type: Python
# implemented: true

"""ALPHA058: WorldQuant Alpha058因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha058Factor(FactorBase):
    name = "alpha058"
    description = "WorldQuant Alpha058因子"
    category = "动量类"

    _engine = None

    @classmethod
    def _get_engine(cls):
        if cls._engine is None:
            cls._engine = FormulaEngine()
        return cls._engine

    def compute(self, df: pd.DataFrame) -> pd.Series:
        engine = self._get_engine()
        return engine.eval(df, "COUNT(CLOSE>DELAY(CLOSE,1),20)/20*100", factor_name="alpha058")
