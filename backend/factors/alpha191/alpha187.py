# name: alpha187
# label: ALPHA187
# category: 高级因子类
# description: 高级复合因子
# formula: SUM((OPEN<=DELAY(OPEN,1)?0:MAX((HIGH-OPEN),(OPEN-DELAY(OPEN,1)))),20)
# code_type: Python
# implemented: true

"""ALPHA187: 高级复合因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha187Factor(FactorBase):
    name = "alpha187"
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
            df, "SUM(IF(OPEN<=DELAY(OPEN,1), 0, MAX((HIGH-OPEN),(OPEN-DELAY(OPEN,1)))),20)", factor_name="alpha187"
        )
