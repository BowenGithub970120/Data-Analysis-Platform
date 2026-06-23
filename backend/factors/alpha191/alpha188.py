# name: alpha188
# label: ALPHA188
# category: 高级因子类
# description: 高级复合因子
# formula: ((HIGH-LOW–SMA(HIGH-LOW,11,2))/SMA(HIGH-LOW,11,2))*100
# code_type: Python
# implemented: true

"""ALPHA188: 高级复合因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha188Factor(FactorBase):
    name = "alpha188"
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
        return engine.eval(df, "((HIGH-LOW–SMA(HIGH-LOW,11,2))/SMA(HIGH-LOW,11,2))*100", factor_name="alpha188")
