"""
backend.src.apps.backtest.infrastructure.experiment — 实验管道模块
============================================

提供策略实验管道的核心能力：
- 市场环境识别 (MarketRegimeService)
- 策略多维评分 (StrategyScoringService)
- 参数变异与进化 (StrategyEvolutionService)
- 优化器 (DifferentialEvolutionOptimizer, TPEOptimizer)
- 实验编排 (ExperimentRunnerService)
- BacktraderAdapter: BacktestRunner Protocol 的 backtrader 实现
"""

from .backtrader_adapter import BacktraderAdapter
from .evolution import StrategyEvolutionService
from .optimizers import DifferentialEvolutionOptimizer, TPEOptimizer, make_optimizer
from .regime import MarketRegimeService
from .runner import ExperimentRunnerService
from .scoring import StrategyScoringService

__all__ = [
    "MarketRegimeService",
    "StrategyScoringService",
    "StrategyEvolutionService",
    "DifferentialEvolutionOptimizer",
    "TPEOptimizer",
    "make_optimizer",
    "ExperimentRunnerService",
    "BacktraderAdapter",
]
