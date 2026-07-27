"""
测试 ic_analyzer — t-test 手动回退路径和边缘情况
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from backend.src.apps.strategies.infrastructure.factor_engine.analysis.ic_analyzer import (
    calc_ic_summary,
)


def _make_ic_df(values):
    return pd.DataFrame(
        {
            "date": pd.date_range("2024-01-01", periods=len(values), freq="D"),
            "ic": values,
            "rank_ic": values,
            "ir": [v * np.sqrt(10) for v in values],
            "n_stocks": [10] * len(values),
        }
    )


class TestICSummaryEdgeCases:
    def test_monotonicity_field_present(self):
        ic_df = _make_ic_df([0.01, -0.02, 0.03, -0.01, 0.02])
        result = calc_ic_summary(ic_df, "test_factor")
        assert result["monotonicity"] is None

    def test_ic_ir_zero_std(self):
        ic_df = _make_ic_df([0.0, 0.0, 0.0])
        result = calc_ic_summary(ic_df, "test_factor")
        assert result["IC_IR"] == 0

    def test_empty_df_returns_empty_dict(self):
        result = calc_ic_summary(pd.DataFrame(), "test_factor")
        assert result == {}

    def test_positive_negative_ic_probs_summary(self):
        ic_df = _make_ic_df([0.03, -0.03, 0.01, -0.01, 0.00])
        result = calc_ic_summary(ic_df, "test_factor")
        assert "P(IC>0.02)" in result
        assert "P(IC<-0.02)" in result
        assert "IC_mean" in result
        assert "Rank_IC" in result
        assert "IC_std" in result
        assert "IR" in result
