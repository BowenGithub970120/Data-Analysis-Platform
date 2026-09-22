"""
Advanced Backtest Features
==========================
统一导出 walk-forward / monte-carlo / vector / genetic / tick / deployment / task_queue
"""

from backend.src.apps.backtest.infrastructure.backtrader_engine.advanced.deployment import (
    ALLOWED_TRANSITIONS,
    PROMOTION_CRITERIA,
    DeploymentManager,
    DeploymentRecord,
    DeploymentStage,
    get_deployment_manager,
)
from backend.src.apps.backtest.infrastructure.backtrader_engine.advanced.genetic_factor import (
    GeneIndividual,
    GeneticResult,
    compute_ic,
    crossover,
    evaluate_expression_safely,
    mutate,
    random_expression,
    run_genetic_factor_mining,
)
from backend.src.apps.backtest.infrastructure.backtrader_engine.advanced.monte_carlo import (
    MonteCarloResult,
    bootstrap_returns,
    compute_max_drawdown,
    compute_sharpe,
    run_monte_carlo,
)
from backend.src.apps.backtest.infrastructure.backtrader_engine.advanced.task_queue import (
    InProcessTaskQueue,
    Task,
    TaskStatus,
    get_task_queue,
)
from backend.src.apps.backtest.infrastructure.backtrader_engine.advanced.tick_data import (
    Tick,
    aggregate_ticks_to_ohlcv,
    backtest_on_ticks,
    compute_tick_metrics,
    ticks_from_csv,
    ticks_from_dataframe,
)
from backend.src.apps.backtest.infrastructure.backtrader_engine.advanced.vector_engine import (
    VectorBTResult,
    grid_search_vector_bt,
    vector_backtest,
)
from backend.src.apps.backtest.infrastructure.backtrader_engine.advanced.walk_forward import (
    WalkForwardResult,
    WalkForwardWindow,
    aggregate_oos_equity,
    compute_aggregated_metrics,
    run_walk_forward,
    split_walk_forward,
)

__all__ = [
    # walk-forward
    "WalkForwardResult",
    "WalkForwardWindow",
    "run_walk_forward",
    "split_walk_forward",
    "aggregate_oos_equity",
    "compute_aggregated_metrics",
    # monte-carlo
    "MonteCarloResult",
    "run_monte_carlo",
    "bootstrap_returns",
    "compute_max_drawdown",
    "compute_sharpe",
    # vector engine
    "VectorBTResult",
    "vector_backtest",
    "grid_search_vector_bt",
    # genetic factor mining
    "GeneIndividual",
    "GeneticResult",
    "run_genetic_factor_mining",
    "random_expression",
    "mutate",
    "crossover",
    "evaluate_expression_safely",
    "compute_ic",
    # tick data
    "Tick",
    "ticks_from_dataframe",
    "ticks_from_csv",
    "aggregate_ticks_to_ohlcv",
    "compute_tick_metrics",
    "backtest_on_ticks",
    # deployment
    "DeploymentManager",
    "DeploymentRecord",
    "DeploymentStage",
    "ALLOWED_TRANSITIONS",
    "PROMOTION_CRITERIA",
    "get_deployment_manager",
    # task queue
    "InProcessTaskQueue",
    "Task",
    "TaskStatus",
    "get_task_queue",
]
