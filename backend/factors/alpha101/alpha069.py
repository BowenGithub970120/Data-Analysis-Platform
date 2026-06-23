# name: alpha069
# label: ALPHA069
# category: 量价类
# description: WorldQuant Alpha069因子
# formula: (SUM(DTM,20)>SUM(DBM,20)? (SUM(DTM,20)-SUM(DBM,20))/SUM(DTM,20): (SUM(DTM,20)=SUM(DBM,20)?0: (SUM(DTM,20)-SUM(DBM,20))/SUM(DBM,20)))
# code_type: Python
# implemented: true

"""ALPHA069: WorldQuant Alpha069因子"""

import pandas as pd

from backend.modules.factor_engine.generate import FactorBase
from backend.modules.factor_engine.generate.formula_engine import FormulaEngine


class Alpha069Factor(FactorBase):
    name = "alpha069"
    description = "WorldQuant Alpha069因子"
    category = "量价类"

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
            "IF(SUM(DTM,20)>SUM(DBM,20), (SUM(DTM,20)-SUM(DBM,20))/SUM(DTM,20), IF(SUM(DTM,20)=SUM(DBM,20), 0, (SUM(DTM,20)-SUM(DBM,20))/SUM(DBM,20)))",
            factor_name="alpha069",
        )
