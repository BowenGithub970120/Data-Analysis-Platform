# name: alpha177
# label: ALPHA177
# category: 高级因子类
# description: 高级复合因子
# formula: ((20-HIGHDAY(HIGH,20))/20)*100
# code_type: Python
# implemented: true

"""ALPHA177: 高级复合因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha177Factor(FactorBase):
    name = "alpha177"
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
        return engine.eval(df, "((20-HIGHDAY(HIGH,20))/20)*100", factor_name="alpha177")
