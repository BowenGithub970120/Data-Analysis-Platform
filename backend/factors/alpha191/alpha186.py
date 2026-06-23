# name: alpha186
# label: ALPHA186
# category: 高级因子类
# description: 高级复合因子
# formula: (MEAN(ABS(SUM((LD>0 & LD>HD)?LD:0,14)*100/SUM(TR,14)-SUM((HD>0 & HD>LD)?HD:0,14)*100/SUM(TR,14))/(SUM((LD>0 & LD>HD)?LD:0,14)*100/SUM(TR,14)+SUM((HD>0 & HD>LD)?HD:0,14)*100/SUM(TR,14))*100,6)+DELAY(MEAN(ABS(SUM((LD>0 & LD>HD)?LD:0,14)*100/SUM(TR,14)-SUM((HD>0 & HD>LD)?HD:0,14)*100/SUM(TR,14))/(SUM((...
# code_type: Python
# implemented: true

"""ALPHA186: 高级复合因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha186Factor(FactorBase):
    name = "alpha186"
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
            "(MEAN(ABS(SUMIF((LD>0 & LD>HD), LD, 0,14)*100/SUM(TR,14)-SUMIF((HD>0 & HD>LD), HD, 0,14)*100/SUM(TR,14))/(SUMIF((LD>0 & LD>HD), LD, 0,14)*100/SUM(TR,14)+SUMIF((HD>0 & HD>LD), HD, 0,14)*100/SUM(TR,14))*100,6)+DELAY(MEAN(ABS(SUMIF((LD>0 & LD>HD), LD, 0,14)*100/SUM(TR,14)-SUMIF((HD>0 & HD>LD), HD, 0,14)*100/SUM(TR,14))/(SUM((...",
            factor_name="alpha186",
        )
