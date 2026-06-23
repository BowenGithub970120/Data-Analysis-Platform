# name: alpha028
# label: ALPHA028
# category: 动量类
# description: 基于价格动量的因子
# formula: scale(((correlation(adv20, low, 5) + ((high + low) / 2)) - close))
# code_type: Python
# implemented: true

"""ALPHA028: 基于价格动量的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha028Factor(FactorBase):
    name = "alpha028"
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
        return engine.eval(
            df, "scale(((correlation(adv20, low, 5) + ((high + low) / 2)) - close))", factor_name="alpha028"
        )
