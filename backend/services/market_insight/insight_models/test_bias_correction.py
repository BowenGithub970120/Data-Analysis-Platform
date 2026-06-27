"""
Batch 7 测试：偏差感知残差修正（连续 N 期检测 + 指数平滑）

测试要点：
1. detect_bias_streak 正向/负向/无 streak
2. exponential_smooth_correction 平滑值在合理范围
3. apply_bias_aware_correction 返回 corrected + info
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..'))

import numpy as np
import pandas as pd
import pytest

from backend.services.market_insight.insight_models.bias_correction import (
    detect_bias_streak,
    exponential_smooth_correction,
    apply_bias_aware_correction,
)


class TestDetectBiasStreak:
    """detect_bias_streak 函数"""

    def test_positive_streak(self):
        """连续 4 期正偏差"""
        residuals = pd.Series([1, -2, 3, 5, 7, 9])
        info = detect_bias_streak(residuals, min_streak=3)
        assert info["has_streak"] is True
        assert info["streak_length"] == 4
        assert info["streak_direction"] == "positive"
        assert len(info["streak_residuals"]) == 4

    def test_negative_streak(self):
        """连续 3 期负偏差"""
        residuals = pd.Series([5, 3, -1, -2, -3, -4])
        info = detect_bias_streak(residuals, min_streak=3)
        assert info["has_streak"] is True
        assert info["streak_length"] == 4
        assert info["streak_direction"] == "negative"

    def test_no_streak(self):
        """交替正负，无连续"""
        residuals = pd.Series([1, -1, 1, -1, 1, -1])
        info = detect_bias_streak(residuals, min_streak=3)
        assert info["has_streak"] is False
        assert info["streak_length"] == 1

    def test_short_series(self):
        """序列太短"""
        residuals = pd.Series([1, 2])
        info = detect_bias_streak(residuals, min_streak=3)
        assert info["has_streak"] is False

    def test_zero_last_residual(self):
        """最后一期为 0"""
        residuals = pd.Series([1, 2, 3, 0])
        info = detect_bias_streak(residuals, min_streak=3)
        assert info["has_streak"] is False
        assert info["last_residual"] == 0.0


class TestExponentialSmoothCorrection:
    """exponential_smooth_correction 函数"""

    def test_basic_smoothing(self):
        """基础平滑"""
        result = exponential_smooth_correction(
            base_correction=100.0,
            streak_residuals=[10, 20, 30],
            smoothing_factor=0.3,
        )
        # 0.5 * 100 + 0.5 * weighted_avg(10,20,30)
        assert 40 < result < 80

    def test_empty_streak(self):
        """空 streak 返回 base_correction"""
        result = exponential_smooth_correction(
            base_correction=50.0,
            streak_residuals=[],
            smoothing_factor=0.3,
        )
        assert result == 50.0

    def test_single_residual(self):
        """单期残差"""
        result = exponential_smooth_correction(
            base_correction=100.0,
            streak_residuals=[50.0],
            smoothing_factor=0.3,
        )
        # 0.5 * 100 + 0.5 * 50 = 75
        assert result == 75.0


class TestApplyBiasAwareCorrection:
    """apply_bias_aware_correction 函数"""

    def test_returns_corrected_and_info(self):
        """返回修正预测和信息"""
        dates = pd.date_range("2024-01-31", periods=24, freq="M")
        actual = pd.Series(np.random.RandomState(42).normal(100, 10, 24), index=dates)
        predictions = pd.Series(actual.values + np.random.RandomState(42).normal(0, 5, 24), index=dates)
        residuals = actual - predictions

        corrected, info = apply_bias_aware_correction(
            aligned_predictions=predictions,
            actual=actual,
            residual_series=residuals,
            alpha=0.5,
            beta=0.3,
        )
        assert isinstance(corrected, pd.Series)
        assert "bias_streak_detected" in info
        assert "streak_length" in info
        assert "smoothing_factor" in info

    def test_correction_changes_predictions(self):
        """修正后预测值应与原预测不同"""
        dates = pd.date_range("2024-01-31", periods=24, freq="M")
        rng = np.random.RandomState(42)
        actual = pd.Series(100 + rng.normal(0, 10, 24), index=dates)
        predictions = pd.Series(100 + rng.normal(0, 8, 24), index=dates)
        residuals = actual - predictions

        corrected, _ = apply_bias_aware_correction(
            aligned_predictions=predictions,
            actual=actual,
            residual_series=residuals,
            alpha=1.0,
            beta=0.5,
        )
        # 至少有些值不同
        diff_count = (corrected != predictions).sum()
        assert diff_count > 0
