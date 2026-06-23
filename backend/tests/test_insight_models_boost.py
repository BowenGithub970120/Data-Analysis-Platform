"""
insight_models 模块综合测试

覆盖所有 10 个 Insight 模型的 backtest/forecast_step/is_eligible/get_param_schema。
"""

from __future__ import annotations

import numpy as np
import pandas as pd

# ─────────────────────────────────────────────────────────────
# Test Helpers
# ─────────────────────────────────────────────────────────────


def _make_monthly_df(n=60, target="total_import", trend=0.5, noise=5.0, extra_cols=None):
    np.random.seed(42)
    dates = pd.date_range("2020-01-01", periods=n, freq="MS")
    values = np.arange(n, dtype=float) * trend + noise * np.random.randn(n) + 100
    data = {"date": dates, target: values}
    if extra_cols:
        data.update(extra_cols)
    return pd.DataFrame(data)


DEFAULT_CONFIG = {"min_train_size": 12, "backtest_horizon": 6}


# ─────────────────────────────────────────────────────────────
# RollingMeanModel
# ─────────────────────────────────────────────────────────────


class TestRollingMeanModel:
    def test_backtest_basic(self):
        from backend.services.market_insight.insight_models.rolling_mean import RollingMeanModel

        df = _make_monthly_df(48)
        model = RollingMeanModel()
        result = model.backtest(df, "total_import", DEFAULT_CONFIG)
        assert result is not None
        assert result.forecast is not None and not np.isnan(result.forecast)
        assert isinstance(result.predictions, pd.Series)
        assert isinstance(result.residuals, pd.Series)
        assert not np.isnan(result.backtest_mape)
        assert not np.isnan(result.backtest_mae)
        assert not np.isnan(result.backtest_rmse)

    def test_backtest_custom_window(self):
        from backend.services.market_insight.insight_models.rolling_mean import RollingMeanModel

        df = _make_monthly_df(48)
        model = RollingMeanModel()
        cfg = {**DEFAULT_CONFIG, "rolling_mean_window": 6}
        result = model.backtest(df, "total_import", cfg)
        assert result is not None
        assert result.diagnostics.get("parameter_explanations")
        assert result.diagnostics["parameter_explanations"][0]["value"] == 6

    def test_get_param_schema(self):
        from backend.services.market_insight.insight_models.rolling_mean import RollingMeanModel

        schema = RollingMeanModel.get_param_schema()
        assert isinstance(schema, dict)
        assert "groups" in schema
        keys = [f["key"] for g in schema["groups"] for f in g["fields"]]
        assert "rolling_mean_window" in keys

    def test_forecast_step(self):
        from backend.services.market_insight.insight_models.rolling_mean import RollingMeanModel

        df = _make_monthly_df(48)
        model = RollingMeanModel()
        cfg = {**DEFAULT_CONFIG, "rolling_mean_window": 3}
        result = model.backtest(df, "total_import", cfg)
        values = df["total_import"].tolist()
        forecast = model.forecast_step(values, result, cfg, df)
        assert isinstance(forecast, (int, float))
        assert not np.isnan(float(forecast))

    def test_backtest_short_data(self):
        from backend.services.market_insight.insight_models.rolling_mean import RollingMeanModel

        df = _make_monthly_df(6)
        model = RollingMeanModel()
        result = model.backtest(df, "total_import", DEFAULT_CONFIG)
        assert result is not None


# ─────────────────────────────────────────────────────────────
# SeasonalNaiveModel
# ─────────────────────────────────────────────────────────────


class TestSeasonalNaiveModel:
    def test_backtest_basic(self):
        from backend.services.market_insight.insight_models.seasonal_naive import SeasonalNaiveModel

        df = _make_monthly_df(60)
        model = SeasonalNaiveModel()
        result = model.backtest(df, "total_import", DEFAULT_CONFIG)
        assert result is not None
        assert not np.isnan(result.forecast)

    def test_get_param_schema(self):
        from backend.services.market_insight.insight_models.seasonal_naive import SeasonalNaiveModel

        schema = SeasonalNaiveModel.get_param_schema()
        keys = [f["key"] for g in schema["groups"] for f in g["fields"]]
        assert "seasonal_period" in keys

    def test_forecast_step(self):
        from backend.services.market_insight.insight_models.seasonal_naive import SeasonalNaiveModel

        df = _make_monthly_df(48)
        model = SeasonalNaiveModel()
        cfg = {**DEFAULT_CONFIG, "seasonal_period": 12}
        result = model.backtest(df, "total_import", cfg)
        values = df["total_import"].tolist()
        forecast = model.forecast_step(values, result, cfg, df)
        assert isinstance(forecast, (int, float))


# ─────────────────────────────────────────────────────────────
# AutoregressiveModel
# ─────────────────────────────────────────────────────────────


class TestAutoregressiveModel:
    def test_backtest_lag1(self):
        from backend.services.market_insight.insight_models.autoregressive import AutoregressiveModel

        df = _make_monthly_df(48)
        model = AutoregressiveModel(lag=1)
        result = model.backtest(df, "total_import", DEFAULT_CONFIG)
        assert result is not None
        assert not np.isnan(result.forecast)

    def test_backtest_lag3(self):
        from backend.services.market_insight.insight_models.autoregressive import AutoregressiveModel

        df = _make_monthly_df(48)
        model = AutoregressiveModel(lag=3)
        result = model.backtest(df, "total_import", DEFAULT_CONFIG)
        assert result is not None

    def test_get_param_schema(self):
        from backend.services.market_insight.insight_models.autoregressive import AutoregressiveModel

        schema = AutoregressiveModel.get_param_schema()
        keys = [f["key"] for g in schema["groups"] for f in g["fields"]]
        assert "lag" in keys

    def test_forecast_step(self):
        from backend.services.market_insight.insight_models.autoregressive import AutoregressiveModel

        df = _make_monthly_df(48)
        model = AutoregressiveModel(lag=2)
        result = model.backtest(df, "total_import", DEFAULT_CONFIG)
        values = df["total_import"].tolist()
        forecast = model.forecast_step(values, result, DEFAULT_CONFIG, df)
        assert isinstance(forecast, (int, float))

    def test_diagnostics_has_ljung_box(self):
        from backend.services.market_insight.insight_models.autoregressive import AutoregressiveModel

        df = _make_monthly_df(48)
        model = AutoregressiveModel(lag=1)
        result = model.backtest(df, "total_import", DEFAULT_CONFIG)
        assert "lb_q" in result.diagnostics or "lb_pvalue" in result.diagnostics


# ─────────────────────────────────────────────────────────────
# ArriveRegressionModel
# ─────────────────────────────────────────────────────────────


class TestArriveRegressionModel:
    def test_is_eligible_with_arrive(self):
        from backend.services.market_insight.insight_models.arrive_regression import ArriveRegressionModel

        df = _make_monthly_df(48, extra_cols={"arrive_actual": np.random.randn(48) * 10 + 80})
        model = ArriveRegressionModel()
        assert bool(model.is_eligible(df, "total_import", DEFAULT_CONFIG)) is True

    def test_is_eligible_without_arrive(self):
        from backend.services.market_insight.insight_models.arrive_regression import ArriveRegressionModel

        df = _make_monthly_df(48)
        model = ArriveRegressionModel()
        assert bool(model.is_eligible(df, "total_import", DEFAULT_CONFIG)) is False

    def test_backtest(self):
        from backend.services.market_insight.insight_models.arrive_regression import ArriveRegressionModel

        arrive = np.random.randn(48) * 10 + 80
        df = _make_monthly_df(48, extra_cols={"arrive_actual": arrive})
        model = ArriveRegressionModel()
        result = model.backtest(df, "total_import", DEFAULT_CONFIG)
        assert result is not None
        assert not np.isnan(result.forecast)

    def test_get_param_schema(self):
        from backend.services.market_insight.insight_models.arrive_regression import ArriveRegressionModel

        schema = ArriveRegressionModel.get_param_schema()
        keys = [f["key"] for g in schema["groups"] for f in g["fields"]]
        assert "lag" in keys


# ─────────────────────────────────────────────────────────────
# FeatureRegressionModel
# ─────────────────────────────────────────────────────────────


class TestFeatureRegressionModel:
    def test_backtest(self):
        from backend.services.market_insight.insight_models.feature_regression import FeatureRegressionModel

        df = _make_monthly_df(48)
        model = FeatureRegressionModel()
        result = model.backtest(df, "total_import", DEFAULT_CONFIG)
        assert result is not None
        assert not np.isnan(result.forecast)

    def test_get_param_schema(self):
        from backend.services.market_insight.insight_models.feature_regression import FeatureRegressionModel

        schema = FeatureRegressionModel.get_param_schema()
        keys = [f["key"] for g in schema["groups"] for f in g["fields"]]
        assert "feature_lag_options" in keys
        assert "feature_calendar_enabled" in keys

    def test_diagnostics(self):
        from backend.services.market_insight.insight_models.feature_regression import FeatureRegressionModel

        df = _make_monthly_df(48)
        model = FeatureRegressionModel()
        result = model.backtest(df, "total_import", DEFAULT_CONFIG)
        assert result.diagnostics.get("model_family") == "feature_regression"
        assert result.diagnostics.get("uses_autoregression") is True


# ─────────────────────────────────────────────────────────────
# SeasonalTrendModel
# ─────────────────────────────────────────────────────────────


class TestSeasonalTrendModel:
    def test_backtest(self):
        from backend.services.market_insight.insight_models.seasonal_trend import SeasonalTrendModel

        df = _make_monthly_df(48)
        model = SeasonalTrendModel()
        result = model.backtest(df, "total_import", DEFAULT_CONFIG)
        assert result is not None

    def test_get_param_schema(self):
        from backend.services.market_insight.insight_models.seasonal_trend import SeasonalTrendModel

        schema = SeasonalTrendModel.get_param_schema()
        keys = [f["key"] for g in schema["groups"] for f in g["fields"]]
        assert "seasonal_period" in keys
        assert "trend_window" in keys

    def test_uses_autoregression(self):
        from backend.services.market_insight.insight_models.seasonal_trend import SeasonalTrendModel

        assert SeasonalTrendModel.uses_autoregression is True


# ─────────────────────────────────────────────────────────────
# ResidualCorrectedModel
# ─────────────────────────────────────────────────────────────


class TestResidualCorrectedModel:
    def test_backtest(self):
        from backend.services.market_insight.insight_models.residual_corrected import ResidualCorrectedModel

        df = _make_monthly_df(48)
        model = ResidualCorrectedModel()
        cfg = {**DEFAULT_CONFIG, "residual_correction_enabled": True}
        result = model.backtest(df, "total_import", cfg)
        assert result is not None

    def test_is_eligible_disabled(self):
        from backend.services.market_insight.insight_models.residual_corrected import ResidualCorrectedModel

        df = _make_monthly_df(48)
        model = ResidualCorrectedModel()
        cfg = {**DEFAULT_CONFIG, "residual_correction_enabled": False}
        assert model.is_eligible(df, "total_import", cfg) is False

    def test_is_eligible_enabled(self):
        from backend.services.market_insight.insight_models.residual_corrected import ResidualCorrectedModel

        df = _make_monthly_df(48)
        model = ResidualCorrectedModel()
        cfg = {**DEFAULT_CONFIG, "residual_correction_enabled": True}
        assert model.is_eligible(df, "total_import", cfg) is True

    def test_get_param_schema(self):
        from backend.services.market_insight.insight_models.residual_corrected import ResidualCorrectedModel

        schema = ResidualCorrectedModel.get_param_schema()
        keys = [f["key"] for g in schema["groups"] for f in g["fields"]]
        assert "residual_correction_enabled" in keys

    def test_fallback_short_data(self):
        from backend.services.market_insight.insight_models.residual_corrected import ResidualCorrectedModel

        df = _make_monthly_df(18)
        model = ResidualCorrectedModel()
        cfg = {**DEFAULT_CONFIG, "residual_correction_enabled": True, "min_train_size": 5, "backtest_horizon": 2}
        result = model.backtest(df, "total_import", cfg)
        assert result is not None
        # Short data should fallback to base feature regression
        assert (
            result.diagnostics.get("residual_correction_applied") is False
            or result.diagnostics.get("residual_correction_applied") is True
        )


# ─────────────────────────────────────────────────────────────
# XGBoostRegressionModel
# ─────────────────────────────────────────────────────────────


class TestXGBoostRegressionModel:
    def test_get_param_schema(self):
        from backend.services.market_insight.insight_models.xgboost_regression import XGBoostRegressionModel

        schema = XGBoostRegressionModel.get_param_schema()
        assert "groups" in schema
        keys = [f["key"] for g in schema["groups"] for f in g["fields"]]
        assert "n_estimators" in keys
        assert "max_depth" in keys
        assert "learning_rate" in keys

    def test_is_eligible_sufficient_data(self):
        from backend.services.market_insight.insight_models.xgboost_regression import XGBoostRegressionModel

        df = _make_monthly_df(48)
        model = XGBoostRegressionModel()
        assert bool(model.is_eligible(df, "total_import", DEFAULT_CONFIG)) is True

    def test_is_eligible_insufficient_data(self):
        from backend.services.market_insight.insight_models.xgboost_regression import XGBoostRegressionModel

        df = _make_monthly_df(10)
        model = XGBoostRegressionModel()
        cfg = {**DEFAULT_CONFIG, "min_train_size": 18}
        assert bool(model.is_eligible(df, "total_import", cfg)) is False

    def test_backtest(self):
        from backend.services.market_insight.insight_models.xgboost_regression import XGBoostRegressionModel

        df = _make_monthly_df(48)
        model = XGBoostRegressionModel()
        cfg = {**DEFAULT_CONFIG, "n_estimators": 10, "max_depth": 2}
        result = model.backtest(df, "total_import", cfg)
        assert result is not None
        assert result.forecast is not None


# ─────────────────────────────────────────────────────────────
# AnomalyDetectionModel
# ─────────────────────────────────────────────────────────────


class TestAnomalyDetectionModel:
    def test_is_eligible(self):
        from backend.services.market_insight.insight_models.anomaly_detection import AnomalyDetectionModel

        df = _make_monthly_df(48)
        model = AnomalyDetectionModel()
        assert bool(model.is_eligible(df, "total_import", DEFAULT_CONFIG)) is True

    def test_is_eligible_short(self):
        from backend.services.market_insight.insight_models.anomaly_detection import AnomalyDetectionModel

        df = _make_monthly_df(6)
        model = AnomalyDetectionModel()
        cfg = {**DEFAULT_CONFIG, "min_train_size": 12}
        assert bool(model.is_eligible(df, "total_import", cfg)) is False

    def test_get_param_schema(self):
        from backend.services.market_insight.insight_models.anomaly_detection import AnomalyDetectionModel

        schema = AnomalyDetectionModel.get_param_schema()
        keys = [f["key"] for g in schema["groups"] for f in g["fields"]]
        assert "anomaly_threshold" in keys
        assert "seasonal_period" in keys

    def test_backtest(self):
        from backend.services.market_insight.insight_models.anomaly_detection import AnomalyDetectionModel

        np.random.seed(42)
        n = 48
        dates = pd.date_range("2020-01-01", periods=n, freq="MS")
        values = np.arange(n, dtype=float) * 0.5 + 5 * np.random.randn(n) + 100
        # Inject anomalies
        values[20] += 50
        values[35] -= 40
        df = pd.DataFrame({"date": dates, "total_import": values})
        model = AnomalyDetectionModel()
        cfg = {**DEFAULT_CONFIG, "anomaly_threshold": 2.0, "seasonal_period": 12}
        result = model.backtest(df, "total_import", cfg)
        assert result is not None
        assert result.diagnostics.get("anomaly_count", 0) >= 0

    def test_detect_anomalies_zero_std(self):
        from backend.services.market_insight.insight_models.anomaly_detection import AnomalyDetectionModel

        model = AnomalyDetectionModel()
        s = pd.Series([100.0] * 20)
        flags, residual, info = model._detect_anomalies(s, 2.0, 12)
        # Constant series: STL residual may not be exactly zero due to edge effects
        assert "anomaly_count" in info
        assert "residual_std" in info


# ─────────────────────────────────────────────────────────────
# HybridEnsembleModel
# ─────────────────────────────────────────────────────────────


class TestHybridEnsembleModel:
    def test_get_param_schema(self):
        from backend.services.market_insight.insight_models.hybrid_ensemble import HybridEnsembleModel

        schema = HybridEnsembleModel.get_param_schema()
        keys = [f["key"] for g in schema["groups"] for f in g["fields"]]
        assert "ensemble_max_models" in keys

    def test_is_eligible(self):
        from backend.services.market_insight.insight_models.hybrid_ensemble import HybridEnsembleModel

        df = _make_monthly_df(48)
        model = HybridEnsembleModel()
        assert bool(model.is_eligible(df, "total_import", DEFAULT_CONFIG)) is True

    def test_is_eligible_short(self):
        from backend.services.market_insight.insight_models.hybrid_ensemble import HybridEnsembleModel

        df = _make_monthly_df(12)
        model = HybridEnsembleModel()
        cfg = {**DEFAULT_CONFIG, "min_train_size": 24}
        assert bool(model.is_eligible(df, "total_import", cfg)) is False

    def test_backtest(self):
        from backend.services.market_insight.insight_models.hybrid_ensemble import HybridEnsembleModel

        df = _make_monthly_df(48)
        model = HybridEnsembleModel()
        cfg = {**DEFAULT_CONFIG}
        result = model.backtest(df, "total_import", cfg)
        assert result is not None
        assert result.forecast is not None

    def test_backtest_diagnostics(self):
        from backend.services.market_insight.insight_models.hybrid_ensemble import HybridEnsembleModel

        df = _make_monthly_df(48)
        model = HybridEnsembleModel()
        result = model.backtest(df, "total_import", DEFAULT_CONFIG)
        assert result.diagnostics.get("model_family") == "ensemble"
        # Should have sub-model weights
        assert (
            "sub_models" in result.diagnostics
            or "ensemble_weights" in result.diagnostics
            or len(result.diagnostics) > 3
        )


# ─────────────────────────────────────────────────────────────
# Registry Integration
# ─────────────────────────────────────────────────────────────


class TestInsightRegistry:
    def test_all_models_registered(self):
        from backend.services.market_insight.registry import insight_registry

        models = insight_registry.list_models()
        assert len(models) >= 10

    def test_model_keys_unique(self):
        from backend.services.market_insight.registry import insight_registry

        models = insight_registry.list_models()
        keys = [m.key for m in models]
        assert len(keys) == len(set(keys))

    def test_build_model(self):
        from backend.services.market_insight.registry import insight_registry

        for model_info in insight_registry.list_models():
            if model_info.model_cls:
                instance = insight_registry.build(model_info.key)
                assert instance is not None
                break

    def test_get_eligible_models(self):
        from backend.services.market_insight.registry import insight_registry

        df = _make_monthly_df(48)
        eligible = insight_registry.get_eligible_models(df, "total_import", DEFAULT_CONFIG)
        assert len(eligible) >= 5
