# name: alpha174
# label: ALPHA174
# category: 高级因子类
# description: 高级复合因子
# formula: SMA((CLOSE>DELAY(CLOSE,1)?STD(CLOSE,20):0),20,1)
# code_type: Python
# implemented: true

"""ALPHA174: 高级复合因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha174Factor(FactorBase):
    name = "alpha174"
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
        return engine.eval(df, "SMA(IF(CLOSE>DELAY(CLOSE,1), STD(CLOSE,20), 0),20,1)", factor_name="alpha174")
