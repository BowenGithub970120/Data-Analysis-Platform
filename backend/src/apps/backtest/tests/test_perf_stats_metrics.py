"""绩效指标命名契约测试。

绩效层的 win_rate 是「日收益 > 0 的占比」，与引擎层的交易胜率
（盈利笔数 / 总笔数）同名不同义。新增 positive_day_ratio 作为明确名字，
win_rate 保留兼容别名；两条计算分支必须同时给出且数值一致。
"""

import pandas as pd
import pytest

from backend.src.apps.backtest.infrastructure.pyfolio_integration.metrics_engine import (
    METRICS_EMPTY,
    _compute_builtin,
    compute_perf_stats,
)


def _returns() -> pd.Series:
    return pd.Series([0.01, -0.004, 0.02, 0.0, -0.012, 0.015, 0.004, -0.003, 0.011, 0.006])


@pytest.mark.parametrize("factory", [compute_perf_stats, _compute_builtin])
def test_positive_day_ratio_matches_up_days(factory):
    r = _returns()
    metrics = factory(r, None, 0.03, 252) if factory is _compute_builtin else factory(r)
    expected = float((r > 0).mean())
    assert metrics["positive_day_ratio"] == pytest.approx(expected, abs=1e-6)
    assert metrics["win_rate"] == pytest.approx(expected, abs=1e-6)
    assert metrics["positive_day_ratio"] == metrics["win_rate"]


def test_empty_placeholder_has_both_keys():
    assert "positive_day_ratio" in METRICS_EMPTY
    assert METRICS_EMPTY["positive_day_ratio"] is None
    assert METRICS_EMPTY["win_rate"] is None


def test_empty_series_returns_placeholder():
    result = compute_perf_stats(pd.Series([], dtype=float))
    assert result["positive_day_ratio"] is None
    assert result["win_rate"] is None
