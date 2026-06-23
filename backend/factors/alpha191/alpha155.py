# name: alpha155
# label: ALPHA155
# category: 波动率类
# description: 基于价格波动率的因子
# formula: SMA(VOLUME,13,2)-SMA(VOLUME,27,2)-SMA(SMA(VOLUME,13,2)-SMA(VOLUME,27,2),10,2)
# code_type: Python
# implemented: true

"""ALPHA155: 基于价格波动率的因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha155Factor(FactorBase):
    name = "alpha155"
    description = "基于价格波动率的因子"
    category = "波动率类"

    _engine = None

    @classmethod
    def _get_engine(cls):
        if cls._engine is None:
            cls._engine = FormulaEngine()
        return cls._engine

    def compute(self, df: pd.DataFrame) -> pd.Series:
        engine = self._get_engine()
        return engine.eval(
            df, "SMA(VOLUME,13,2)-SMA(VOLUME,27,2)-SMA(SMA(VOLUME,13,2)-SMA(VOLUME,27,2),10,2)", factor_name="alpha155"
        )
