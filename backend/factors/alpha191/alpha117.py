# name: alpha117
# label: ALPHA117
# category: 量价类
# description: 结合成交量和价格的因子
# formula: RANK((HIGH - LOW) / VOLUME)
# code_type: Python
# implemented: true

"""ALPHA117: 结合成交量和价格的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha117Factor(FactorBase):
    name = "alpha117"
    description = "结合成交量和价格的因子"
    category = "量价类"

    _engine = None

    @classmethod
    def _get_engine(cls):
        if cls._engine is None:
            cls._engine = FormulaEngine()
        return cls._engine

    def compute(self, df: pd.DataFrame) -> pd.Series:
        engine = self._get_engine()
        return engine.eval(df, "RANK((HIGH - LOW) / VOLUME)", factor_name="alpha117")
