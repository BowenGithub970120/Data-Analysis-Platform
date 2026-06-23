# name: alpha184
# label: ALPHA184
# category: 高级因子类
# description: 高级复合因子
# formula: (RANK(CORR(DELAY((OPEN - CLOSE), 1), CLOSE, 200)) + RANK((OPEN - CLOSE)))
# code_type: Python
# implemented: true

"""ALPHA184: 高级复合因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha184Factor(FactorBase):
    name = "alpha184"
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
        return engine.eval(
            df, "(RANK(CORR(DELAY((OPEN - CLOSE), 1), CLOSE, 200)) + RANK((OPEN - CLOSE)))", factor_name="alpha184"
        )
