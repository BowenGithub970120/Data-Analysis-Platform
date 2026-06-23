# name: alpha189
# label: ALPHA189
# category: 高级因子类
# description: 高级复合因子
# formula: MEAN(ABS(CLOSE-MEAN(CLOSE,6)),6)
# code_type: Python
# implemented: true

"""ALPHA189: 高级复合因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha189Factor(FactorBase):
    name = "alpha189"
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
        return engine.eval(df, "MEAN(ABS(CLOSE-MEAN(CLOSE,6)),6)", factor_name="alpha189")
