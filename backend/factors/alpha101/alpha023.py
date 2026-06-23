# name: alpha023
# label: ALPHA023
# category: 动量类
# description: 基于价格动量的因子
# formula: (((sum(high, 20) / 20) < high) ? (-1 * delta(high, 2)) : 0)
# code_type: Python
# implemented: true

"""ALPHA023: 基于价格动量的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha023Factor(FactorBase):
    name = "alpha023"
    description = "基于价格动量的因子"
    category = "动量类"

    _engine = None

    @classmethod
    def _get_engine(cls):
        if cls._engine is None:
            cls._engine = FormulaEngine()
        return cls._engine

    def compute(self, df: pd.DataFrame) -> pd.Series:
        engine = self._get_engine()
        return engine.eval(df, "IF(((sum(high, 20) / 20) < high), (-1 * delta(high, 2)), 0)", factor_name="alpha023")
