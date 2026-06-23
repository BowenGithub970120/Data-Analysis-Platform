# name: alpha014
# label: ALPHA014
# category: 动量类
# description: 基于价格动量的因子
# formula: ((-1 * rank(delta(returns, 3))) * correlation(open, volume, 10))
# code_type: Python
# implemented: true

"""ALPHA014: 基于价格动量的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha014Factor(FactorBase):
    name = "alpha014"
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
            df, "((-1 * rank(delta(returns, 3))) * correlation(open, volume, 10))", factor_name="alpha014"
        )
