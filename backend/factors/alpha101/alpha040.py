# name: alpha040
# label: ALPHA040
# category: 动量类
# description: 基于价格动量的因子
# formula: ((-1 * rank(stddev(high, 10))) * correlation(high, volume, 10))
# code_type: Python
# implemented: true

"""ALPHA040: 基于价格动量的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha040Factor(FactorBase):
    name = "alpha040"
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
            df, "((-1 * rank(stddev(high, 10))) * correlation(high, volume, 10))", factor_name="alpha040"
        )
