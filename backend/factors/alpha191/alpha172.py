# name: alpha172
# label: ALPHA172
# category: 高级因子类
# description: 高级复合因子
# formula: MEAN(ABS(SUM((LD>0 & LD>HD)?LD:0,14)*100/SUM(TR,14)-SUM((HD>0 &HD>LD)?HD:0,14)*100/SUM(TR,14))/(SUM((LD>0 & LD>HD)?LD:0,14)*100/SUM(TR,14)+SUM((HD>0 &HD>LD)?HD:0,14)*100/SUM(TR,14))*100,6)         TR = Max(Max(self.high-self.low,Abs(self.high-Delay(self.close,1))),Abs(self.low-Delay(self.close,1))) ...
# code_type: Python
# implemented: true

"""ALPHA172: 高级复合因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha172Factor(FactorBase):
    name = "alpha172"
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
            "MEAN(ABS(SUMIF((LD>0 & LD>HD), LD, 0,14)*100/SUM(TR,14)-SUMIF((HD>0 &HD>LD), HD, 0,14)*100/SUM(TR,14))/(SUMIF((LD>0 & LD>HD), LD, 0,14)*100/SUM(TR,14)+SUMIF((HD>0 &HD>LD), HD, 0,14)*100/SUM(TR,14))*100,6)",
            factor_name="alpha172",
        )
