"""绩效归因瀑布的分解自洽性测试。

锁定口径：总收益 = 市场Beta贡献 + Alpha残差 - 换手拖累。
历史上 residual_alpha 预先扣掉 turnover_drag，瀑布又单列一根负的
「换手拖累」柱，导致各项之和 = 总收益 - 2×换手拖累。
"""

import pandas as pd
import pytest

from backend.src.apps.backtest.infrastructure.pyfolio_integration import (
    compute_attribution_analysis,
)


def _returns() -> pd.Series:
    return pd.Series(
        [0.01, -0.005, 0.02, 0.008, -0.012, 0.015, 0.004, -0.003, 0.011, 0.006],
        index=pd.date_range("2024-01-01", periods=10, freq="D"),
    )


def _benchmark() -> pd.Series:
    return pd.Series(
        [0.006, -0.003, 0.012, 0.005, -0.008, 0.009, 0.002, -0.002, 0.007, 0.004],
        index=pd.date_range("2024-01-01", periods=10, freq="D"),
    )


def _transactions() -> pd.DataFrame:
    return pd.DataFrame({"commission": [6.5, 7.2, 5.9, 8.1]})


def test_waterfall_parts_sum_to_total_return():
    result = compute_attribution_analysis(_returns(), _benchmark(), _transactions())
    summary = result["summary"]
    waterfall = result["waterfall"]

    parts = [item["value"] for item in waterfall if not item.get("is_total")]
    assert sum(parts) == pytest.approx(summary["total_return"], abs=1e-5)

    # 换手拖累只出现一次，且为负值
    drags = [item for item in waterfall if item["name"] == "换手拖累"]
    assert len(drags) == 1
    assert drags[0]["value"] == pytest.approx(-summary["turnover_drag"], abs=1e-6)

    total_bars = [item for item in waterfall if item.get("is_total")]
    assert len(total_bars) == 1
    assert total_bars[0]["value"] == pytest.approx(summary["total_return"], abs=1e-6)


def test_absolute_commission_not_in_waterfall_but_kept_in_summary():
    result = compute_attribution_analysis(_returns(), _benchmark(), _transactions())
    names = [item["name"] for item in result["waterfall"]]
    assert "手续费(绝对额)" not in names
    assert result["summary"]["commission_cost"] == pytest.approx(27.7, abs=0.01)
    assert "decomposition" in result["summary"]


def test_waterfall_chart_matches_waterfall_items():
    result = compute_attribution_analysis(_returns(), _benchmark(), _transactions())
    chart = result["waterfall_chart"]
    assert chart["xAxis"]["data"] == [item["name"] for item in result["waterfall"]]
    assert chart["series"][0]["data"] == [item["value"] for item in result["waterfall"]]


def test_without_benchmark_still_self_consistent():
    result = compute_attribution_analysis(_returns(), None, _transactions())
    parts = [item["value"] for item in result["waterfall"] if not item.get("is_total")]
    assert sum(parts) == pytest.approx(result["summary"]["total_return"], abs=1e-5)
    assert result["summary"]["benchmark_total_return"] == 0.0


def test_without_transactions_has_no_drag():
    result = compute_attribution_analysis(_returns(), _benchmark(), None)
    assert result["summary"]["turnover_drag"] == 0.0
    parts = [item["value"] for item in result["waterfall"] if not item.get("is_total")]
    assert sum(parts) == pytest.approx(result["summary"]["total_return"], abs=1e-5)


def test_empty_returns_returns_message():
    result = compute_attribution_analysis(pd.Series([], dtype=float))
    assert result == {"message": "收益率为空，无法计算归因"}
