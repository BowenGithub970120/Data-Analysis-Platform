# name: alpha180
# label: ALPHA180
# category: 高级因子类
# description: 高级复合因子
# formula: ((MEAN(VOLUME,20) < VOLUME) ? ((-1 * TSRANK(ABS(DELTA(CLOSE, 7)), 60)) * SIGN(DELTA(CLOSE, 7)) : (-1 *VOLUME)))         cond = (Mean(self.volume,20) < self.volume)         part = self.close.copy(deep=True)         part.loc[:, :] = None         part[cond] = (-1 * Tsrank(Abs(Delta(self.close, 7)), 60)...
# code_type: Python
# implemented: true

"""ALPHA180: 高级复合因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha180Factor(FactorBase):
    name = "alpha180"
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
        return engine.eval(
            df,
            "IF(MEAN(VOLUME, 20) < VOLUME, (-1 * TSRANK(ABS(DELTA(CLOSE, 7)), 60)) * SIGN(DELTA(CLOSE, 7)), -1 * VOLUME)",
            factor_name="alpha180",
        )
