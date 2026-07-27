"""
测试 backend.src.apps.strategies.infrastructure.factor_engine.preprocess.pipeline — 管线中性化路径
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from backend.src.apps.strategies.infrastructure.factor_engine.preprocess.pipeline import PreprocessPipeline


@pytest.fixture
def simple_df():
    np.random.seed(42)
    n = 15
    return pd.DataFrame(
        {
            "date": ["2024-01-01"] * 5 + ["2024-01-02"] * 5 + ["2024-01-03"] * 5,
            "symbol": ["A", "B", "C", "D", "E"] * 3,
            "factor_a": np.random.randn(n),
        }
    )


class TestPreprocessPipelineNeutralizeOptions:
    def test_market_value_neutralize_in_pipeline(self, simple_df):
        df = simple_df.copy()
        df["total_mv"] = np.random.uniform(1e6, 1e9, len(df))
        pipe = PreprocessPipeline(
            outlier_method="none",
            standardize_method="none",
            neutralize_methods=["market_value"],
        )
        result = pipe.apply(df, ["factor_a"])
        assert "factor_a" in result.columns

    def test_barra_neutralize_in_pipeline(self, simple_df):
        df = simple_df.copy()
        df["total_mv"] = np.random.uniform(1e6, 1e9, len(df))
        pipe = PreprocessPipeline(
            outlier_method="none",
            standardize_method="none",
            neutralize_methods=["barra"],
            barra_factor_cols=["total_mv"],
        )
        result = pipe.apply(df, ["factor_a"])
        assert "factor_a" in result.columns

    def test_full_pipeline_with_all_steps(self, simple_df):
        np.random.seed(42)
        df = simple_df.copy()
        df["total_mv"] = np.random.uniform(1e6, 1e9, len(df))
        pipe = PreprocessPipeline(
            outlier_method="3std",
            standardize_method="zscore",
            neutralize_methods=["market_value"],
        )
        result = pipe.apply(df, ["factor_a"])
        assert "factor_a" in result.columns

    def test_empty_neutralize_list_is_none(self, simple_df):
        pipe = PreprocessPipeline(
            outlier_method="none",
            standardize_method="none",
        )
        assert pipe.neutralize_methods == []
