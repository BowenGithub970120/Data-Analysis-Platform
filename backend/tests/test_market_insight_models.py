"""测试 market_insight 模型注册器 + 桥接层

所有模型实现已迁移到 insight_models/ 目录，由 InsightRegistry 管理。
本测试通过注册器构造模型实例并验证 backtest / forecast 行为。
"""

import os
import sys
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from backend.src.apps.market_insight.domain.constants import DEFAULT_RUNTIME_CONFIG, ModelResult
from backend.src.apps.market_insight.domain.registry import insight_registry


def _make_monthly_df(n: int = 48, base: float = 100.0) -> pd.DataFrame:
    """创建带季节性和趋势的模拟月度数据"""
    dates = pd.date_range("2022-01-01", periods=n, freq="MS")
    np.random.seed(42)
    seasonal = 10 * np.sin(np.arange(n) * 2 * np.pi / 12)
    trend = np.arange(n) * 0.3
    noise = np.random.randn(n) * 2
    values = base + seasonal + trend + noise
    return pd.DataFrame({"date": dates, "total_import": values})


def _make_monthly_df_with_arrive(n: int = 48) -> pd.DataFrame:
    """创建同时含 total_import 和 arrive_actual 的模拟数据"""
    df = _make_monthly_df(n)
    np.random.seed(99)
    df["arrive_actual"] = df["total_import"].shift(1) + np.random.randn(n) * 3
    return df


def _default_runtime() -> dict:
    return dict(DEFAULT_RUNTIME_CONFIG)


# ── 工具函数测试（仍保留在 models.py）────────────────────────────────


class TestSafeLinearFit(unittest.TestCase):
    def test_basic_fit(self):
        from backend.src.apps.market_insight.domain.models import _safe_linear_fit

        x = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
        y = np.array([2.0, 4.0, 6.0, 8.0, 10.0])
        coeffs = _safe_linear_fit(x, y)
        self.assertAlmostEqual(coeffs[1], 2.0, places=5)
        self.assertAlmostEqual(coeffs[0], 0.0, places=5)

    def test_with_intercept(self):
        from backend.src.apps.market_insight.domain.models import _safe_linear_fit

        x = np.array([1.0, 2.0, 3.0])
        y = np.array([3.0, 5.0, 7.0])
        coeffs = _safe_linear_fit(x, y)
        self.assertAlmostEqual(coeffs[0], 1.0, places=5)
        self.assertAlmostEqual(coeffs[1], 2.0, places=5)


class TestBuildFeatureDesign(unittest.TestCase):
    def test_basic(self):
        from backend.src.apps.market_insight.domain.models import _build_feature_design

        df = _make_monthly_df(36)
        config = _default_runtime()
        design_df, feature_cols = _build_feature_design(df, "total_import", config)
        self.assertIn("time_index", design_df.columns)
        self.assertIn("lag_1", design_df.columns)
        self.assertIn("lag_12", design_df.columns)
        self.assertIn("rolling_mean_3", design_df.columns)
        self.assertTrue(len(feature_cols) > 0)
        self.assertIn("lag_1", feature_cols)

    def test_exclude_target_col(self):
        from backend.src.apps.market_insight.domain.models import _build_feature_design

        df = _make_monthly_df(36)
        config = _default_runtime()
        _, feature_cols = _build_feature_design(df, "total_import", config)
        self.assertNotIn("total_import", feature_cols)
        self.assertNotIn("date", feature_cols)

    def test_with_arrive_column(self):
        from backend.src.apps.market_insight.domain.models import _build_feature_design

        df = _make_monthly_df_with_arrive(36)
        config = _default_runtime()
        design_df, _ = _build_feature_design(df, "total_import", config)
        self.assertIn("arrive_lag_1", design_df.columns)

    def test_custom_lags_and_windows(self):
        from backend.src.apps.market_insight.domain.models import _build_feature_design

        df = _make_monthly_df(36)
        config = _default_runtime()
        config["selected_feature_lags"] = [1, 3]
        config["feature_rolling_windows"] = [5]
        design_df, feature_cols = _build_feature_design(df, "total_import", config)
        self.assertIn("lag_1", design_df.columns)
        self.assertIn("lag_3", design_df.columns)
        self.assertNotIn("lag_2", design_df.columns)
        self.assertIn("rolling_mean_5", design_df.columns)

    def test_calendar_disabled(self):
        from backend.src.apps.market_insight.domain.models import _build_feature_design

        df = _make_monthly_df(36)
        config = _default_runtime()
        config["feature_calendar_enabled"] = False
        _, feature_cols = _build_feature_design(df, "total_import", config)
        month_dummies = [c for c in feature_cols if c.startswith("month_")]
        self.assertEqual(len(month_dummies), 0)


class TestPredictWithCoeffs(unittest.TestCase):
    def test_basic(self):
        from backend.src.apps.market_insight.domain.models import _predict_with_coeffs

        coeffs = np.array([1.0, 2.0])
        row = pd.Series({"feature_a": 3.0})
        result = _predict_with_coeffs(coeffs, row, ["feature_a"])
        self.assertAlmostEqual(result, 7.0, places=5)

    def test_missing_feature_defaults_zero(self):
        from backend.src.apps.market_insight.domain.models import _predict_with_coeffs

        coeffs = np.array([1.0, 2.0])
        row = pd.Series({})
        result = _predict_with_coeffs(coeffs, row, ["feature_a"])
        self.assertAlmostEqual(result, 1.0, places=5)


class TestMakeNextFeatureRow(unittest.TestCase):
    def test_basic(self):
        from backend.src.apps.market_insight.domain.models import _build_feature_design, _make_next_feature_row

        df = _make_monthly_df(36)
        config = _default_runtime()
        design_df, feature_cols = _build_feature_design(df, "total_import", config)
        next_row = _make_next_feature_row(design_df, "total_import", feature_cols, 150.0)
        self.assertIsNotNone(next_row["date"])
        self.assertIn("time_index", next_row)
        self.assertIn("lag_1", next_row)


# ── 通过注册器测试所有模型 ────────────────────────────────────────────────

MODEL_KEYS = [
    "autoregressive",
    "seasonal_trend",
    "feature_regression",
    "residual_corrected_regression",
]


class TestRegistryModelsBacktest(unittest.TestCase):
    """验证注册器中所有模型的 backtest 返回 ModelResult"""

    def _get_eligible_keys(self, df, config):
        return insight_registry.get_eligible_models(df, config.get("target_col", "total_import"), config)

    @unittest.skip("seasonal_naive 模型已于 v1.x 移除")
    def test_seasonal_naive_returns_model_result(self):
        df = _make_monthly_df(36)
        config = _default_runtime()
        instance = insight_registry.build("seasonal_naive")
        result = instance.backtest(df, "total_import", config)
        self.assertIsInstance(result, ModelResult)
        self.assertEqual(result.model_name, "季节性朴素")

    @unittest.skip("seasonal_naive 模型已于 v1.x 移除")
    def test_seasonal_naive_diagnostics(self):
        df = _make_monthly_df(36)
        config = _default_runtime()
        instance = insight_registry.build("seasonal_naive")
        result = instance.backtest(df, "total_import", config)
        self.assertEqual(result.diagnostics["model_family"], "seasonal_baseline")

    @unittest.skip("rolling_mean 模型已于 v1.x 移除")
    def test_rolling_mean_returns_model_result(self):
        df = _make_monthly_df(36)
        config = _default_runtime()
        instance = insight_registry.build("rolling_mean")
        result = instance.backtest(df, "total_import", config)
        self.assertIsInstance(result, ModelResult)
        self.assertEqual(result.model_name, "滚动均值")

    def test_autoregressive_returns_model_result(self):
        df = _make_monthly_df(36)
        config = _default_runtime()
        instance = insight_registry.build("autoregressive")
        result = instance.backtest(df, "total_import", config)
        self.assertIsInstance(result, ModelResult)
        self.assertEqual(result.model_name, "自回归")
        self.assertTrue(result.diagnostics.get("uses_autoregression"))

    def test_autoregressive_lag(self):
        from backend.src.apps.market_insight.infrastructure.models.autoregressive import AutoregressiveModel

        df = _make_monthly_df(36)
        config = _default_runtime()
        instance = AutoregressiveModel(lag=2)
        result = instance.backtest(df, "total_import", config)
        self.assertEqual(result.diagnostics.get("lag_order"), 2)

    def test_seasonal_trend_returns_model_result(self):
        df = _make_monthly_df(36)
        config = _default_runtime()
        instance = insight_registry.build("seasonal_trend")
        result = instance.backtest(df, "total_import", config)
        self.assertIsInstance(result, ModelResult)
        self.assertEqual(result.model_name, "季节趋势回归")
        self.assertTrue(result.diagnostics.get("uses_autoregression"))

    def test_feature_regression_returns_model_result(self):
        df = _make_monthly_df(48)
        config = _default_runtime()
        instance = insight_registry.build("feature_regression")
        result = instance.backtest(df, "total_import", config)
        self.assertIsInstance(result, ModelResult)
        self.assertEqual(result.model_name, "特征工程回归")

    def test_feature_regression_short_data(self):
        df = _make_monthly_df(5)
        config = _default_runtime()
        instance = insight_registry.build("feature_regression")
        result = instance.backtest(df, "total_import", config)
        self.assertIsInstance(result, ModelResult)
        self.assertIn("skipped", result.diagnostics)

    def test_residual_corrected_regression_returns(self):
        df = _make_monthly_df(48)
        config = _default_runtime()
        instance = insight_registry.build("residual_corrected_regression")
        result = instance.backtest(df, "total_import", config)
        self.assertIsInstance(result, ModelResult)
        self.assertEqual(result.model_name, "残差修正回归")

    def test_residual_corrected_regression_short_fallback(self):
        df = _make_monthly_df(10)
        config = _default_runtime()
        instance = insight_registry.build("residual_corrected_regression")
        result = instance.backtest(df, "total_import", config)
        self.assertFalse(result.diagnostics.get("residual_correction_applied", False))


class TestHybridEnsembleBacktest(unittest.TestCase):
    def test_returns_model_result(self):
        df = _make_monthly_df(36)
        config = _default_runtime()
        instance = insight_registry.build("hybrid_ensemble")
        result = instance.backtest(df, "total_import", config)
        self.assertIsInstance(result, ModelResult)
        self.assertEqual(result.model_name, "混合集成")

    def test_diagnostics(self):
        df = _make_monthly_df(36)
        config = _default_runtime()
        instance = insight_registry.build("hybrid_ensemble")
        result = instance.backtest(df, "total_import", config)
        self.assertEqual(result.diagnostics["model_family"], "ensemble")
        self.assertIn("ensemble_members", result.diagnostics)
        self.assertIn("ensemble_weights", result.diagnostics)


# ── 桥接层测试 ────────────────────────────────────────────────────────────


class TestChooseCandidateModels(unittest.TestCase):
    def test_basic(self):
        from backend.src.apps.market_insight.domain.models import choose_candidate_models

        df = _make_monthly_df(36)
        config = _default_runtime()
        result = choose_candidate_models(df, config)
        self.assertIsInstance(result, dict)
        # seasonal_naive 已移除，验证 autoregressive 仍被选为候选
        self.assertIn("autoregressive", result)

    def test_with_enough_data(self):
        from backend.src.apps.market_insight.domain.models import choose_candidate_models

        df = _make_monthly_df(48)
        config = _default_runtime()
        result = choose_candidate_models(df, config)
        self.assertIn("feature_regression", result)

    def test_insufficient_data(self):
        from backend.src.apps.market_insight.domain.models import choose_candidate_models

        df = _make_monthly_df(10)
        config = _default_runtime()
        result = choose_candidate_models(df, config)
        self.assertNotIn("feature_regression", result)
        self.assertNotIn("hybrid_ensemble", result)


class TestBuildModelRecommendations(unittest.TestCase):
    def test_basic(self):
        from backend.src.apps.market_insight.domain.models import (
            build_model_recommendations,
            choose_candidate_models,
        )

        df = _make_monthly_df(36)
        config = _default_runtime()
        candidates = choose_candidate_models(df, config)
        recs = build_model_recommendations(df, candidates)
        self.assertIsInstance(recs, list)
        self.assertTrue(len(recs) > 0)
        self.assertIn("value", recs[0])
        self.assertIn("priority", recs[0])

    def test_empty_series(self):
        from backend.src.apps.market_insight.domain.models import build_model_recommendations

        dates = pd.date_range("2024-01-01", periods=10, freq="MS")
        df = pd.DataFrame({"date": dates, "total_import": [np.nan] * 10})
        candidates = {}
        recs = build_model_recommendations(df, candidates)
        self.assertEqual(len(recs), 0)

    def test_sorted_by_priority(self):
        from backend.src.apps.market_insight.domain.models import (
            build_model_recommendations,
            choose_candidate_models,
        )

        df = _make_monthly_df(36)
        config = _default_runtime()
        candidates = choose_candidate_models(df, config)
        recs = build_model_recommendations(df, candidates)
        priorities = [r["priority"] for r in recs]
        self.assertEqual(priorities, sorted(priorities, reverse=True))


class TestChooseTotalModel(unittest.TestCase):
    def test_auto_mode(self):
        from backend.src.apps.market_insight.domain.models import choose_total_model

        df = _make_monthly_df(36)
        config = _default_runtime()
        selected, candidates, recs, recommended = choose_total_model(df, "auto", config)
        self.assertIsInstance(selected, ModelResult)

    def test_specific_model(self):
        from backend.src.apps.market_insight.domain.models import choose_total_model

        df = _make_monthly_df(36)
        config = _default_runtime()
        # seasonal_naive 已移除，改用 autoregressive
        selected, _, _, _ = choose_total_model(df, "autoregressive", config)
        self.assertEqual(selected.model_name, "自回归")

    def test_recommended_mode(self):
        from backend.src.apps.market_insight.domain.models import choose_total_model

        df = _make_monthly_df(36)
        config = _default_runtime()
        selected, _, recs, recommended = choose_total_model(df, "recommended", config)
        self.assertEqual(recommended, recs[0]["value"])

    def test_invalid_model_raises(self):
        from backend.src.apps.market_insight.domain.models import choose_total_model

        df = _make_monthly_df(36)
        config = _default_runtime()
        with self.assertRaises(ValueError):
            choose_total_model(df, "nonexistent_model", config)


class TestIterativeForecast(unittest.TestCase):
    def _run_forecast(self, model_key, horizon=3):
        from backend.src.apps.market_insight.domain.models import (
            choose_candidate_models,
            iterative_forecast,
        )

        df = _make_monthly_df(36)
        config = _default_runtime()
        candidates = choose_candidate_models(df, config)
        model = candidates[model_key]
        forecasts = iterative_forecast(df, model, horizon, config)
        return forecasts

    @unittest.skip("seasonal_naive 模型已于 v1.x 移除")
    def test_seasonal_naive(self):
        forecasts = self._run_forecast("seasonal_naive", 3)
        self.assertEqual(len(forecasts), 3)
        self.assertTrue(all(isinstance(v, float) for v in forecasts))

    @unittest.skip("rolling_mean 模型已于 v1.x 移除")
    def test_rolling_mean(self):
        forecasts = self._run_forecast("rolling_mean", 2)
        self.assertEqual(len(forecasts), 2)

    def test_autoregressive(self):
        forecasts = self._run_forecast("autoregressive", 1)
        self.assertEqual(len(forecasts), 1)

    def test_unknown_model_fallback(self):
        from backend.src.apps.market_insight.domain.models import ModelResult, iterative_forecast

        df = _make_monthly_df(36)
        config = _default_runtime()
        model = ModelResult("unknown", 100.0, 5.0, 3.0, 4.0, pd.Series(dtype=float), pd.Series(dtype=float), {})
        forecasts = iterative_forecast(df, model, 2, config)
        self.assertEqual(len(forecasts), 2)
        self.assertAlmostEqual(forecasts[0], forecasts[1])


if __name__ == "__main__":
    unittest.main()
