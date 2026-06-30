"""
Batch 5 测试：因子分析反哺预测（factor_bridge）

测试要点：
1. compute_factor_scores 正确计算 PCA 因子得分
2. 因子列被正确注入 monthly_df
3. 特征太少时跳过 PCA
4. should_use_factor_scores 正确判断
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

import numpy as np
import pandas as pd

from backend.services.market_insight.factor_bridge import (
    compute_factor_scores,
    should_use_factor_scores,
)


def _make_multivariate_df(n: int = 60, seed: int = 42) -> pd.DataFrame:
    """生成含多个相关特征的 DataFrame（适合 PCA）。"""
    rng = np.random.RandomState(seed)
    dates = pd.date_range("2022-01-31", periods=n, freq="M")
    # 3 个独立因子
    f1 = rng.normal(0, 1, n)
    f2 = rng.normal(0, 1, n)
    f3 = rng.normal(0, 1, n)
    # 6 个观测特征（是 3 个因子的线性组合 + 噪声）
    return pd.DataFrame(
        {
            "date": dates,
            "total_import": 100000 + f1 * 5000 + f2 * 2000,
            "feat_1": f1 * 1.0 + f2 * 0.3 + rng.normal(0, 0.1, n),
            "feat_2": f1 * 0.8 + f3 * 0.5 + rng.normal(0, 0.1, n),
            "feat_3": f2 * 1.2 + f3 * 0.2 + rng.normal(0, 0.1, n),
            "feat_4": f1 * 0.5 + f2 * 0.7 + f3 * 0.3 + rng.normal(0, 0.1, n),
            "feat_5": f1 * 0.3 + f3 * 1.0 + rng.normal(0, 0.1, n),
            "feat_6": f2 * 0.9 + f1 * 0.2 + rng.normal(0, 0.1, n),
        }
    )


class TestComputeFactorScores:
    """compute_factor_scores 函数"""

    def test_returns_factor_cols(self):
        """返回因子列名列表"""
        df = _make_multivariate_df(60)
        df_out, factor_cols, info = compute_factor_scores(df, n_components=3)
        assert len(factor_cols) == 3
        assert all(c.startswith("factor_") for c in factor_cols)
        assert "factor_1" in factor_cols

    def test_factors_added_to_df(self):
        """因子列被正确注入 DataFrame"""
        df = _make_multivariate_df(60)
        df_out, factor_cols, _ = compute_factor_scores(df, n_components=2)
        for col in factor_cols:
            assert col in df_out.columns, f"因子列 {col} 应在 DataFrame 中"

    def test_explained_variance(self):
        """解释方差应 >= 0.85（默认阈值）"""
        df = _make_multivariate_df(60)
        _, _, info = compute_factor_scores(df, n_components=None, variance_threshold=0.85)
        assert info["cumulative_variance"] >= 0.85
        assert info["n_components"] <= 5

    def test_auto_n_components(self):
        """自动选择因子个数"""
        df = _make_multivariate_df(60)
        _, _, info = compute_factor_scores(df, n_components=None)
        assert 1 <= info["n_components"] <= 5

    def test_too_few_features_skipped(self):
        """特征太少时跳过"""
        df = pd.DataFrame(
            {
                "date": pd.date_range("2024-01-31", periods=12, freq="M"),
                "total_import": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
                "feat_1": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
            }
        )
        df_out, factor_cols, info = compute_factor_scores(df)
        assert info["skipped"] is True
        assert factor_cols == []

    def test_with_feature_cols_argument(self):
        """指定 feature_cols 参数"""
        df = _make_multivariate_df(60)
        _, factor_cols, _ = compute_factor_scores(df, feature_cols=["feat_1", "feat_2", "feat_3"], n_components=2)
        assert len(factor_cols) == 2

    def test_factor_values_not_nan(self):
        """因子得分不应为 NaN"""
        df = _make_multivariate_df(60)
        df_out, factor_cols, _ = compute_factor_scores(df, n_components=3)
        for col in factor_cols:
            assert not df_out[col].isna().any(), f"因子列 {col} 不应含 NaN"

    def test_pca_info_contents(self):
        """pca_info 包含必要字段"""
        df = _make_multivariate_df(60)
        _, _, info = compute_factor_scores(df, n_components=3)
        assert "n_components" in info
        assert "explained_variance_ratio" in info
        assert "cumulative_variance" in info
        assert "feature_cols_used" in info


class TestShouldUseFactorScores:
    """should_use_factor_scores 函数"""

    def test_enabled_and_sufficient_data(self):
        """启用且有足够数据时返回 True"""
        df = _make_multivariate_df(60)
        rc = {"use_factor_scores": True}
        assert should_use_factor_scores(df, "total_import", rc) is True

    def test_disabled(self):
        """未启用时返回 False"""
        df = _make_multivariate_df(60)
        rc = {"use_factor_scores": False}
        assert should_use_factor_scores(df, "total_import", rc) is False

    def test_insufficient_samples(self):
        """样本不足时返回 False"""
        df = _make_multivariate_df(6)
        rc = {"use_factor_scores": True}
        assert should_use_factor_scores(df, "total_import", rc) is False

    def test_fewer_than_2_features(self):
        """特征太少时返回 False"""
        df = pd.DataFrame(
            {
                "date": pd.date_range("2024-01-31", periods=24, freq="M"),
                "total_import": range(24),
            }
        )
        rc = {"use_factor_scores": True}
        assert should_use_factor_scores(df, "total_import", rc) is False
