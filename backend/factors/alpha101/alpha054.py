# name: alpha054
# label: ALPHA054
# category: 动量类
# description: 基于价格动量的因子
# formula: ((-1 * ((low - close) * (open^5))) / ((low - high) * (close^5)))
# code_type: Python
# implemented: true

"""ALPHA054: 基于价格动量的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha054Factor(FactorBase):
    name = "alpha054"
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
            df, "((-1 * ((low - close) * (open^5))) / ((low - high) * (close^5)))", factor_name="alpha054"
        )
