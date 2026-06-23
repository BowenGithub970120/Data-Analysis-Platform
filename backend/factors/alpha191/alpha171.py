# name: alpha171
# label: ALPHA171
# category: 高级因子类
# description: 高级复合因子
# formula: ((-1 * ((LOW - CLOSE) * (OPEN^5))) / ((CLOSE - HIGH) * (CLOSE^5)))
# code_type: Python
# implemented: true

"""ALPHA171: 高级复合因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha171Factor(FactorBase):
    name = "alpha171"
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
            df, "((-1 * ((LOW - CLOSE) * (OPEN^5))) / ((CLOSE - HIGH) * (CLOSE^5)))", factor_name="alpha171"
        )
