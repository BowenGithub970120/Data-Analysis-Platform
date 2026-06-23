# name: alpha043
# label: ALPHA043
# category: 动量类
# description: 基于价格动量的因子
# formula: (ts_rank((volume / adv20), 20) * ts_rank((-1 * delta(close, 7)), 8))
# code_type: Python
# implemented: true

"""ALPHA043: 基于价格动量的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha043Factor(FactorBase):
    name = "alpha043"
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
            df, "(ts_rank((volume / adv20), 20) * ts_rank((-1 * delta(close, 7)), 8))", factor_name="alpha043"
        )
