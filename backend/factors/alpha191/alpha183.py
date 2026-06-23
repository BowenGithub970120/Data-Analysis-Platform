# name: alpha183
# label: ALPHA183
# category: 高级因子类
# description: 高级复合因子
# formula: (RANK(CORR(DELAY((OPEN - CLOSE), 1), CLOSE, 200)) + RANK((OPEN - CLOSE)))
# code_type: Python
# implemented: true

"""ALPHA183: 高级复合因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha183Factor(FactorBase):
    name = "alpha183"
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
            df, "(RANK(CORR(DELAY((OPEN - CLOSE), 1), CLOSE, 200)) + RANK((OPEN - CLOSE)))", factor_name="alpha183"
        )
