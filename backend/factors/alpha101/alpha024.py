# name: alpha024
# label: ALPHA024
# category: 动量类
# description: 基于价格动量的因子
# formula: ((((delta((sum(close, 100) / 100), 100) / delay(close, 100)) < 0.05) ||((delta((sum(close, 100) / 100), 100) / delay(close, 100)) == 0.05)) ? (-1 * (close - ts_min(close,100))) : (-1 * delta(close, 3)))
# code_type: Python
# implemented: true

"""ALPHA024: 基于价格动量的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha024Factor(FactorBase):
    name = "alpha024"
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
            df,
            "IF((np.logical_or(((delta((sum(close, 100) / 100), 100) / delay(close, 100)) < 0.05), ((delta((sum(close, 100) / 100), 100) / delay(close, 100)) == 0.05))), (-1 * (close - ts_min(close,100))), (-1 * delta(close, 3)))",
            factor_name="alpha024",
        )
