# name: alpha178
# label: ALPHA178
# category: 高级因子类
# description: 高级复合因子
# formula: (CLOSE-DELAY(CLOSE,1))/DELAY(CLOSE,1)*VOLUME
# code_type: Python
# implemented: true

"""ALPHA178: 高级复合因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha178Factor(FactorBase):
    name = "alpha178"
    description = "高级复合因子"
    category = "高级因子类"

    _engine = None

    @classmethod
    def _get_engine(cls):
        if cls._engine is None:
            cls._engine = FormulaEngine()
        return cls._engine

    def compute(self, df: pd.DataFrame) -> pd.Series:
        engine = self._get_engine()
        return engine.eval(df, "(CLOSE-DELAY(CLOSE,1))/DELAY(CLOSE,1)*VOLUME", factor_name="alpha178")
