"""
测试 standardize — z_score 无日期分组路径
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from backend.src.apps.strategies.infrastructure.factor_engine.preprocess.standardize import z_score


class TestZScoreNoDateGroup:
    def test_no_date_column(self):
        df = pd.DataFrame(
            {
                "factor_a": [1.0, 2.0, 3.0, 4.0, 5.0],
                "factor_b": [10.0, 20.0, 30.0, 40.0, 50.0],
            }
        )
        result = z_score(df, ["factor_a"])
        assert "factor_a" in result.columns
        assert abs(result["factor_a"].mean()) < 1e-10

    def test_no_date_column_zero_std(self):
        df = pd.DataFrame(
            {
                "factor_a": [5.0, 5.0, 5.0, 5.0, 5.0],
            }
        )
        result = z_score(df, ["factor_a"])
        assert result["factor_a"].isna().all()

    def test_no_date_column_multiple_factors(self):
        df = pd.DataFrame(
            {
                "factor_a": [1.0, 2.0, 3.0, 4.0, 5.0],
                "factor_b": [10.0, 20.0, 30.0, 40.0, 50.0],
            }
        )
        result = z_score(df, ["factor_a", "factor_b"])
        assert abs(result["factor_a"].mean()) < 1e-10
        assert abs(result["factor_b"].mean()) < 1e-10

    def test_no_date_returns_same_shape(self):
        df = pd.DataFrame(
            {
                "factor_a": np.random.randn(20),
                "extra": np.random.randn(20),
            }
        )
        result = z_score(df, ["factor_a"])
        assert len(result) == 20
        assert "extra" in result.columns
