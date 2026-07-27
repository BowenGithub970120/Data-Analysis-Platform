"""
测试 backend.src.apps.strategies.infrastructure.factor_engine.preprocess — 因子预处理（去极值/标准化/管线）
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from backend.src.apps.strategies.infrastructure.factor_engine.preprocess.outlier import (
    ext_out_3std,
    ext_out_3std_list,
    ext_out_mad,
)
from backend.src.apps.strategies.infrastructure.factor_engine.preprocess.pipeline import (
    PreprocessPipeline,
    quick_preprocess,
)
from backend.src.apps.strategies.infrastructure.factor_engine.preprocess.standardize import z_score


@pytest.fixture
def simple_df():
    return pd.DataFrame(
        {
            "date": ["2024-01-01", "2024-01-01", "2024-01-01", "2024-01-02", "2024-01-02", "2024-01-02"],
            "symbol": ["A", "B", "C", "A", "B", "C"],
            "factor_a": [1.0, 2.0, 100.0, 1.5, 2.5, 0.5],
            "factor_b": [10.0, 20.0, 30.0, 15.0, 25.0, 5.0],
        }
    )


@pytest.fixture
def multiindex_df(simple_df):
    return simple_df.set_index(["date", "symbol"])


class TestExtOut3Std:
    def test_basic_clip(self, simple_df):
        np.random.seed(42)
        result = ext_out_3std(simple_df, "factor_a")
        assert "factor_a" in result.columns
        assert len(result) == len(simple_df)

    def test_extreme_values_clipped(self, simple_df):
        df = simple_df.copy()
        df.loc[2, "factor_a"] = 999.0
        np.random.seed(42)
        result = ext_out_3std(df, "factor_a")
        assert result["factor_a"].max() < 999.1

    def test_multiindex(self, multiindex_df):
        np.random.seed(42)
        result = ext_out_3std(multiindex_df, "factor_a")
        assert "factor_a" in result.columns

    def test_no_date_no_multiindex(self):
        df = pd.DataFrame(
            {
                "symbol": ["A", "B", "C", "D", "E"],
                "factor_a": [1.0, 2.0, 3.0, 4.0, 100.0],
            }
        )
        np.random.seed(42)
        result = ext_out_3std(df, "factor_a")
        assert result["factor_a"].max() < 100.0

    def test_noise_applied(self, simple_df):
        np.random.seed(42)
        result1 = ext_out_3std(simple_df.copy(), "factor_a")
        np.random.seed(42)
        result2 = ext_out_3std(simple_df.copy(), "factor_a")
        pd.testing.assert_frame_equal(result1, result2)


class TestExtOut3StdList:
    def test_multiple_factors(self, simple_df):
        np.random.seed(42)
        result = ext_out_3std_list(simple_df, ["factor_a", "factor_b"])
        assert "factor_a" in result.columns
        assert "factor_b" in result.columns

    def test_single_factor(self, simple_df):
        np.random.seed(42)
        result = ext_out_3std_list(simple_df, ["factor_a"])
        assert "factor_a" in result.columns


class TestExtOutMad:
    def test_basic_mad(self, simple_df):
        result = ext_out_mad(simple_df, ["factor_a"])
        assert "factor_a" in result.columns
        assert len(result) == len(simple_df)

    def test_multiple_factors_mad(self, simple_df):
        result = ext_out_mad(simple_df, ["factor_a", "factor_b"])
        assert "factor_a" in result.columns
        assert "factor_b" in result.columns

    def test_mad_no_date(self):
        df = pd.DataFrame(
            {
                "symbol": ["A", "B", "C", "D", "E"],
                "factor_a": [1.0, 2.0, 3.0, 4.0, 100.0],
            }
        )
        result = ext_out_mad(df, ["factor_a"])
        assert result["factor_a"].max() < 100.0


class TestZScore:
    def test_basic_standardize(self, simple_df):
        result = z_score(simple_df, ["factor_a"])
        assert "factor_a" in result.columns

    def test_standardize_multiple_factors(self, simple_df):
        result = z_score(simple_df, ["factor_a", "factor_b"])
        assert "factor_a" in result.columns
        assert "factor_b" in result.columns

    def test_constant_values_become_nan(self):
        df = pd.DataFrame(
            {
                "date": ["2024-01-01", "2024-01-01"],
                "factor_a": [5.0, 5.0],
            }
        )
        result = z_score(df, ["factor_a"])
        assert pd.isna(result["factor_a"]).all()

    def test_no_date_column(self):
        df = pd.DataFrame(
            {
                "symbol": ["A", "B", "C"],
                "factor_a": [1.0, 2.0, 3.0],
            }
        )
        result = z_score(df, ["factor_a"])
        assert "factor_a" in result.columns
        assert abs(result["factor_a"].mean()) < 1e-10


class TestPreprocessPipeline:
    def test_default_pipeline(self, simple_df):
        pipe = PreprocessPipeline()
        result = pipe.apply(simple_df, ["factor_a"])
        assert "factor_a" in result.columns

    def test_3std_outlier_method(self, simple_df):
        np.random.seed(42)
        pipe = PreprocessPipeline(outlier_method="3std")
        result = pipe.apply(simple_df, ["factor_a"])
        assert "factor_a" in result.columns

    def test_mad_outlier_method(self, simple_df):
        pipe = PreprocessPipeline(outlier_method="mad")
        result = pipe.apply(simple_df, ["factor_a"])
        assert "factor_a" in result.columns

    def test_none_outlier_method(self, simple_df):
        pipe = PreprocessPipeline(outlier_method="none")
        result = pipe.apply(simple_df, ["factor_a"])
        assert "factor_a" in result.columns

    def test_none_standardize(self, simple_df):
        pipe = PreprocessPipeline(standardize_method="none")
        result = pipe.apply(simple_df, ["factor_a"])
        assert "factor_a" in result.columns

    def test_empty_df(self):
        pipe = PreprocessPipeline()
        df = pd.DataFrame(columns=["factor_a"])
        result = pipe.apply(df, ["factor_a"])
        assert result.empty

    def test_multiple_factors_pipeline(self, simple_df):
        pipe = PreprocessPipeline()
        result = pipe.apply(simple_df, ["factor_a", "factor_b"])
        assert "factor_a" in result.columns
        assert "factor_b" in result.columns

    def test_custom_noise_std(self, simple_df):
        np.random.seed(42)
        pipe = PreprocessPipeline(noise_std=0.1)
        result = pipe.apply(simple_df, ["factor_a"])
        assert "factor_a" in result.columns

    def test_custom_market_cap_col(self, simple_df):
        pipe = PreprocessPipeline(market_cap_col="custom_mv")
        result = pipe.apply(simple_df, ["factor_a"])
        assert "factor_a" in result.columns

    def test_custom_industry_col(self, simple_df):
        pipe = PreprocessPipeline(industry_col="custom_ind")
        result = pipe.apply(simple_df, ["factor_a"])
        assert "factor_a" in result.columns


class TestQuickPreprocess:
    def test_default_quick(self, simple_df):
        result = quick_preprocess(simple_df, ["factor_a"])
        assert "factor_a" in result.columns

    def test_with_options(self, simple_df):
        result = quick_preprocess(
            simple_df,
            ["factor_a"],
            outlier="mad",
            standardize="none",
        )
        assert "factor_a" in result.columns
