"""
Backtrader 回测执行逻辑 — Router 层 re-export 桥接
====================================================
纯业务逻辑已迁移至 backend.src.apps.backtest.infrastructure.backtest_execution，
消除 Service → Router 的反向依赖。

本文件保留向后兼容（测试等处通过 router 路径导入），
所有符号直接从 service 层 re-export。
"""

from backend.src.apps.backtest.infrastructure.backtest_execution import (  # noqa: F401
    apply_benchmark_metrics,
    build_batch_results,
    build_engine_result_payload,
    build_optimization_results,
    build_strategy_class,
    build_strategy_feeds,
    execute_backtest_sync,
    resolve_primary_and_reference_feed,
)
