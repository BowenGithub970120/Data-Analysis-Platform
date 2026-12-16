"""
Scoring Port — backtest 对外暴露的公共评分接口
==============================================

其他 app（如 strategies）只能引用本文件，不得穿透到 backtest.application 或 backtest.infrastructure。

内部实现委托给 backtest.application.scoring_port.ScoringService。
"""

from backend.src.apps.backtest.application.scoring_port import ScoringService

__all__ = ["ScoringService"]
