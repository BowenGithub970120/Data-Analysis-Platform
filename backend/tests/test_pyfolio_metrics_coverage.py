"""
Pyfolio Metrics Engine 覆盖率测试
=================================
覆盖模块：backend/modules/pyfolio_integration/metrics_engine.py
目标覆盖率：80%

测试策略：
- 测试 compute_perf_stats 各项指标计算
"""

import numpy as np
import pandas as pd


class TestComputePerfStats:
    """compute_perf_stats 主函数测试"""

    def test_basic_computation(self):
        from backend.src.apps.backtest.infrastructure.pyfolio_integration.metrics_engine import compute_perf_stats

        returns = pd.Series([0.01, -0.02, 0.03, 0.01, -0.01, 0.02, -0.01, 0.01, 0.02, -0.01])
        result = compute_perf_stats(returns)

        assert isinstance(result, dict)
        assert "total_return" in result
        assert "annual_return" in result
        assert "sharpe_ratio" in result
        assert "max_drawdown" in result
        assert "volatility" in result
        assert "sortino_ratio" in result
        assert "calmar_ratio" in result

    def test_empty_returns(self):
        from backend.src.apps.backtest.infrastructure.pyfolio_integration.metrics_engine import compute_perf_stats

        result = compute_perf_stats(pd.Series([], dtype=float))
        assert isinstance(result, dict)
        assert result.get("total_return") == 0 or result.get("total_return") is None

    def test_none_returns(self):
        from backend.src.apps.backtest.infrastructure.pyfolio_integration.metrics_engine import compute_perf_stats

        result = compute_perf_stats(None)
        assert isinstance(result, dict)

    def test_with_benchmark(self):
        from backend.src.apps.backtest.infrastructure.pyfolio_integration.metrics_engine import compute_perf_stats

        returns = pd.Series([0.01, -0.02, 0.03, 0.01, -0.01])
        benchmark = pd.Series([0.005, -0.01, 0.02, 0.008, -0.005])
        result = compute_perf_stats(returns, benchmark_returns=benchmark)

        assert isinstance(result, dict)
        assert "total_return" in result

    def test_constant_returns(self):
        from backend.src.apps.backtest.infrastructure.pyfolio_integration.metrics_engine import compute_perf_stats

        result = compute_perf_stats(pd.Series([0.01, 0.01, 0.01]))
        assert isinstance(result, dict)
        assert result.get("volatility") == 0 or result.get("volatility") is None

    def test_single_return(self):
        from backend.src.apps.backtest.infrastructure.pyfolio_integration.metrics_engine import compute_perf_stats

        result = compute_perf_stats(pd.Series([0.01]))
        assert isinstance(result, dict)

    def test_all_nan_returns(self):
        from backend.src.apps.backtest.infrastructure.pyfolio_integration.metrics_engine import compute_perf_stats

        result = compute_perf_stats(pd.Series([np.nan, np.nan, np.nan]))
        assert isinstance(result, dict)

    def test_win_rate_in_result(self):
        from backend.src.apps.backtest.infrastructure.pyfolio_integration.metrics_engine import compute_perf_stats

        returns = pd.Series([0.01, -0.02, 0.03, 0.01, -0.01])
        result = compute_perf_stats(returns)

        assert "win_rate" in result
        assert isinstance(result["win_rate"], (int, float))


class TestMetricsEmpty:
    """METRICS_EMPTY 常量测试"""

    def test_metrics_empty_structure(self):
        from backend.src.apps.backtest.infrastructure.pyfolio_integration.metrics_engine import METRICS_EMPTY

        assert isinstance(METRICS_EMPTY, dict)
        assert "total_return" in METRICS_EMPTY
        assert "sharpe_ratio" in METRICS_EMPTY
