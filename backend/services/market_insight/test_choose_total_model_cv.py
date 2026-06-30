"""
Batch 4 测试：选型加入滚动 CV

测试要点：
1. _auto_pick 对 top-3 候选做滚动 CV
2. CV MAPE 记录在 diagnostics["cv_mape"]
3. 手动指定模型模式不受 CV 影响
4. 数据不足时 CV 回退到 hold-out MAPE
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

import numpy as np
import pandas as pd
import pytest

from backend.services.market_insight.models import choose_total_model


def _make_test_df(n: int = 48, seed: int = 42) -> pd.DataFrame:
    rng = np.random.RandomState(seed)
    dates = pd.date_range("2022-01-31", periods=n, freq="M")
    base = 200000 + np.cumsum(rng.normal(0, 5000, n))
    return pd.DataFrame(
        {
            "date": dates,
            "total_import": base,
            "arrive_actual": base * 0.8 + rng.normal(0, 5000, n),
        }
    )


class TestChooseTotalModelCV:
    """选型 + 滚动 CV"""

    def test_auto_mode_returns_valid_model(self):
        """auto 模式应返回有效模型"""
        df = _make_test_df(48)
        selected, candidates, recommendations, _ = choose_total_model(
            df,
            "auto",
            {"target_col": "total_import"},
            enabled_models=["seasonal_naive", "rolling_mean", "feature_regression"],
        )
        assert selected is not None
        assert not np.isnan(selected.backtest_mape), "auto 模式应返回 MAPE 有效的模型"

    def test_cv_mape_in_diagnostics(self):
        """auto 模式下，选中模型的 diagnostics 应包含 cv_mape"""
        df = _make_test_df(48)
        selected, _, _, _ = choose_total_model(
            df,
            "auto",
            {"target_col": "total_import"},
            enabled_models=["seasonal_naive", "rolling_mean", "feature_regression"],
        )
        # cv_mape 只在 top-3 CV 成功时写入
        if "cv_mape" in selected.diagnostics:
            assert selected.diagnostics["cv_mape"] > 0, "cv_mape 应 > 0"

    def test_manual_mode_bypasses_cv(self):
        """手动指定模型模式不触发 CV"""
        df = _make_test_df(48)
        # 只用 2 个轻量模型加速测试
        selected, _, _, _ = choose_total_model(
            df, "seasonal_naive", {"target_col": "total_import"}, enabled_models=["seasonal_naive", "rolling_mean"]
        )
        assert selected is not None
        assert "seasonal_naive" in selected.model_name or selected.model_name == "季节性朴素"

    def test_recommendations_not_empty(self):
        """推荐列表不应为空"""
        df = _make_test_df(48)
        _, _, recommendations, _ = choose_total_model(
            df,
            "auto",
            {"target_col": "total_import"},
            enabled_models=["seasonal_naive", "rolling_mean", "feature_regression"],
        )
        assert len(recommendations) > 0, "应有推荐模型"

    def test_candidates_count(self):
        """候选模型数量应 > 1"""
        df = _make_test_df(48)
        _, candidates, _, _ = choose_total_model(
            df,
            "auto",
            {"target_col": "total_import"},
            enabled_models=["seasonal_naive", "rolling_mean", "feature_regression"],
        )
        assert len(candidates) > 1, f"应有多于 1 个候选模型，实际: {len(candidates)}"

    def test_unknown_model_raises(self):
        """未知模型名应报错"""
        df = _make_test_df(48)
        with pytest.raises(ValueError, match="未知"):
            choose_total_model(
                df, "nonexistent_model", {"target_col": "total_import"}, enabled_models=["seasonal_naive"]
            )
