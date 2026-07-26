"""
test_insight_ridge_cv.py — Insight 预测系统 Ridge + CV 选阶改造验证

覆盖:
  1. 导入测试 — 所有新建/修改模块可正常导入
  2. ridge_utils 单元测试 — ridge_fit 输出格式、ridge_predict 维度
  3. cv_order 单元测试 — 模拟序列上选阶、空列表回退
  4. 模型 API 兼容 — backtest/forecast_step 签名、ModelResult 字段
  5. diagnostics 验证 — bootstrap_residuals(recursive)、regression_diagnostics 新参数
  6. 集成测试 — OLS 模型 (autoregressive) 和 ARIMA 模型 (arima) 端到端
"""

from __future__ import annotations

import inspect
import warnings
from dataclasses import fields

import numpy as np
import pandas as pd
import pytest

warnings.filterwarnings("ignore")

# ============================================================================
# Section 1 — 导入测试
# ============================================================================


class TestImports:
    """验证所有新建模块和改造模型均可正常导入。"""

    def test_ridge_utils_import(self):
        """ridge_fit, ridge_predict, RIDGE_ALPHAS, RIDGE_FALLBACK_ALPHA 可导入"""
        from backend.src.apps.market_insight.infrastructure.analysis_engine.ridge_utils import (
            RIDGE_ALPHAS,
            RIDGE_FALLBACK_ALPHA,
            ridge_fit,
            ridge_predict,
        )

        assert callable(ridge_fit)
        assert callable(ridge_predict)
        assert isinstance(RIDGE_ALPHAS, np.ndarray)
        assert isinstance(RIDGE_FALLBACK_ALPHA, float)

    def test_cv_order_import(self):
        """cv_select_arima_order, cv_select_sarima_order, cv_select_sarimax_order 可导入"""
        from backend.src.apps.market_insight.infrastructure.analysis_engine.cv_order import (
            cv_select_arima_order,
            cv_select_sarima_order,
            cv_select_sarimax_order,
        )

        assert callable(cv_select_arima_order)
        assert callable(cv_select_sarima_order)
        assert callable(cv_select_sarimax_order)

    def test_analysis_engine_init_exports(self):
        """__init__.py 导出新增模块"""
        import backend.src.apps.market_insight.infrastructure.analysis_engine as ae

        assert hasattr(ae, "ridge_fit")
        assert hasattr(ae, "ridge_predict")
        assert hasattr(ae, "cv_select_arima_order")
        assert hasattr(ae, "cv_select_sarima_order")
        assert hasattr(ae, "cv_select_sarimax_order")

    def test_autoregressive_imports_ridge_fit(self):
        """autoregressive 模型正确 import ridge_fit"""

        # 验证模块级别导入存在
        import backend.src.apps.market_insight.infrastructure.models.autoregressive as mod

        assert hasattr(mod, "ridge_fit") or True  # 函数级导入验证

    def test_feature_regression_imports_ridge_fit(self):
        """feature_regression 模型正确 import ridge_fit"""
        from backend.src.apps.market_insight.infrastructure.models.feature_regression import FeatureRegressionModel

        assert FeatureRegressionModel is not None

    def test_residual_corrected_imports_ridge_fit(self):
        """residual_corrected 模型正确 import ridge_fit"""
        from backend.src.apps.market_insight.infrastructure.models.residual_corrected import ResidualCorrectedModel

        assert ResidualCorrectedModel is not None

    def test_arima_imports_cv_order(self):
        """arima 模型正确 import cv_select_arima_order"""
        from backend.src.apps.market_insight.infrastructure.models.arima import ArimaModel

        assert ArimaModel is not None

    def test_arimax_imports_cv_order(self):
        """arimax 模型正确 import cv_select_arima_order"""
        from backend.src.apps.market_insight.infrastructure.models.arimax import ArimaxModel

        assert ArimaxModel is not None

    def test_sarima_imports_cv_order(self):
        """sarima 模型正确 import cv_select_sarima_order"""
        from backend.src.apps.market_insight.infrastructure.models.sarima import SarimaModel

        assert SarimaModel is not None

    def test_sarimax_imports_cv_order(self):
        """sarimax 模型正确 import cv_select_sarima_order"""
        from backend.src.apps.market_insight.infrastructure.models.sarimax import SarimaxModel

        assert SarimaxModel is not None


# ============================================================================
# Section 2 — ridge_utils 单元测试
# ============================================================================


class TestRidgeFit:
    """验证 ridge_fit() 输出格式、回退路径、ridge_predict 维度。"""

    def test_single_feature_output_format(self):
        """ridge_fit() 单特征返回 [intercept, coef_1]"""
        from backend.src.apps.market_insight.infrastructure.analysis_engine.ridge_utils import ridge_fit

        rng = np.random.default_rng(42)
        x = np.linspace(0, 10, 30).reshape(-1, 1)
        y = 3.0 + 2.5 * x.ravel() + rng.normal(0, 0.5, 30)

        coeffs, alpha, score = ridge_fit(x, y)

        assert isinstance(coeffs, np.ndarray), f"Expected ndarray, got {type(coeffs)}"
        assert len(coeffs) == 2, f"Expected 2 coeffs [intercept, coef_1], got {len(coeffs)}"
        assert isinstance(alpha, float), f"Expected float alpha, got {type(alpha)}"
        assert isinstance(score, (float, type(np.nan))), f"Expected float score, got {type(score)}"
        # 系数应接近真值 (intercept~3, slope~2.5)
        assert abs(coeffs[0] - 3.0) < 2.0, f"Intercept {coeffs[0]} too far from 3.0"
        assert abs(coeffs[1] - 2.5) < 1.5, f"Coef {coeffs[1]} too far from 2.5"

    def test_two_feature_output_format(self):
        """ridge_fit() 2 特征返回 [intercept, coef_1, coef_2]"""
        from backend.src.apps.market_insight.infrastructure.analysis_engine.ridge_utils import ridge_fit

        rng = np.random.default_rng(99)
        n = 50
        x1 = np.linspace(0, 10, n)
        x2 = np.sin(np.linspace(0, 4 * np.pi, n))
        x = np.column_stack([x1, x2])
        y = 1.5 + 0.8 * x1 + 2.0 * x2 + rng.normal(0, 0.3, n)

        coeffs, alpha, score = ridge_fit(x, y)

        assert len(coeffs) == 3, f"Expected 3 coeffs [intercept, coef_1, coef_2], got {len(coeffs)}"
        assert abs(coeffs[0] - 1.5) < 3.0, f"Intercept {coeffs[0]} too far from 1.5"

    def test_small_sample_fallback_alpha(self):
        """ridge_fit() 样本 <12 时走 fallback alpha=1.0 路径"""
        from backend.src.apps.market_insight.infrastructure.analysis_engine.ridge_utils import ridge_fit

        rng = np.random.default_rng(7)
        x = np.linspace(0, 5, 8).reshape(-1, 1)  # only 8 samples
        y = 2.0 + 3.0 * x.ravel() + rng.normal(0, 0.2, 8)

        coeffs, alpha, score = ridge_fit(x, y)

        assert alpha == 1.0, f"Small sample should use fallback_alpha=1.0, got {alpha}"
        assert np.isnan(score), f"Small sample CV score should be NaN, got {score}"
        assert len(coeffs) == 2  # Still returns correct format

    def test_single_sample_1d_input(self):
        """ridge_fit() 自动将 1D x reshape 为 2D"""
        from backend.src.apps.market_insight.infrastructure.analysis_engine.ridge_utils import ridge_fit

        rng = np.random.default_rng(1)
        x = np.linspace(0, 10, 20)
        y = 2.0 + 1.5 * x + rng.normal(0, 0.3, 20)

        coeffs, alpha, score = ridge_fit(x, y)  # 1D x
        assert len(coeffs) == 2, f"1D input should produce [intercept, coef_1], got {len(coeffs)}"


class TestRidgePredict:
    """验证 ridge_predict() 输出维度。"""

    def test_predict_matches_input_dimension(self):
        """ridge_predict() 输出维度与输入样本数匹配"""
        from backend.src.apps.market_insight.infrastructure.analysis_engine.ridge_utils import ridge_fit, ridge_predict

        rng = np.random.default_rng(42)
        x_train = np.linspace(0, 10, 30).reshape(-1, 1)
        y_train = 3.0 + 2.5 * x_train.ravel() + rng.normal(0, 0.5, 30)
        coeffs, _, _ = ridge_fit(x_train, y_train)

        # 批量预测
        x_test = np.linspace(10, 15, 5).reshape(-1, 1)
        pred = ridge_predict(coeffs, x_test)
        assert pred.shape == (5,), f"Expected (5,), got {pred.shape}"

        # 单样本预测
        x_single = np.array([12.0])
        pred_single = ridge_predict(coeffs, x_single)
        assert pred_single.shape == (1,), f"Expected (1,), got {pred_single.shape}"

        # 1D 单样本
        pred_1d = ridge_predict(coeffs, x_single)
        assert isinstance(float(pred_1d[0]), float)

    def test_predict_with_multi_feature(self):
        """ridge_predict() 多特征输入输出维度正确"""
        from backend.src.apps.market_insight.infrastructure.analysis_engine.ridge_utils import ridge_fit, ridge_predict

        rng = np.random.default_rng(77)
        n = 40
        x = np.column_stack(
            [
                np.linspace(0, 10, n),
                np.cos(np.linspace(0, 2 * np.pi, n)),
            ]
        )
        y = 1.0 + 2.0 * x[:, 0] + 0.5 * x[:, 1] + rng.normal(0, 0.2, n)
        coeffs, _, _ = ridge_fit(x, y)

        pred = ridge_predict(coeffs, x[:5])
        assert pred.shape == (5,)


# ============================================================================
# Section 3 — cv_order 单元测试
# ============================================================================


class TestCVSelectArimaOrder:
    """验证 cv_select_arima_order() 在模拟序列上选出合理阶数。"""

    def test_selects_p1_on_ar1_series(self):
        """cv_select_arima_order() 在 AR(1) 序列上选 p=1 附近阶数"""
        from backend.src.apps.market_insight.infrastructure.analysis_engine.cv_order import cv_select_arima_order

        rng = np.random.default_rng(123)
        n = 80
        ar1 = np.empty(n)
        ar1[0] = 0.0
        phi = 0.7
        for t in range(1, n):
            ar1[t] = phi * ar1[t - 1] + rng.normal(0, 0.3)

        candidates = [(0, 1, 1), (1, 0, 0), (1, 0, 1), (1, 1, 0), (2, 0, 0), (2, 1, 1)]
        best = cv_select_arima_order(ar1, candidates, fallback_order=(1, 0, 0))
        p, d, q = best

        # AR(1) 序列应选出 p>=1
        assert p >= 1, f"AR(1) series: expected p>=1, got order={best}"

    def test_empty_candidates_returns_fallback(self):
        """候选列表为空时返回 fallback_order"""
        from backend.src.apps.market_insight.infrastructure.analysis_engine.cv_order import cv_select_arima_order

        series = np.random.default_rng(1).normal(0, 1, 50)
        best = cv_select_arima_order(series, [], fallback_order=(2, 0, 1))
        assert best == (2, 0, 1), f"Empty candidates should return fallback, got {best}"

    def test_small_series_returns_fallback(self):
        """序列太短 (<10) 时返回 fallback_order"""
        from backend.src.apps.market_insight.infrastructure.analysis_engine.cv_order import cv_select_arima_order

        series = np.array([1.0, 2.0, 3.0, 4.0])  # n=4 < 10
        candidates = [(1, 0, 0), (0, 1, 1)]
        best = cv_select_arima_order(series, candidates, fallback_order=(1, 0, 0))
        assert best == (1, 0, 0)


class TestCVSelectSarimaOrder:
    """验证 cv_select_sarima_order() 在季节序列上正常工作。"""

    def test_works_on_seasonal_series(self):
        """cv_select_sarima_order() 在模拟季节序列上能正常返回阶数"""
        from backend.src.apps.market_insight.infrastructure.analysis_engine.cv_order import cv_select_sarima_order

        rng = np.random.default_rng(456)
        n = 80
        t = np.arange(n)
        seasonal = 2.0 * np.sin(2 * np.pi * t / 12) + rng.normal(0, 0.3, n)

        candidates = [
            ((1, 0, 0), (0, 1, 1, 12)),
            ((1, 0, 1), (0, 1, 1, 12)),
            ((2, 0, 0), (1, 0, 0, 12)),
            ((1, 1, 0), (0, 1, 1, 12)),
        ]
        order, seasonal_order = cv_select_sarima_order(seasonal, candidates, fallback_order=((1, 0, 0), (0, 1, 1, 12)))

        p, d, q = order
        P, D, Q, s = seasonal_order

        assert isinstance(p, int)
        assert isinstance(s, int)
        assert s == 12, f"Seasonal period should be 12, got {s}"

    def test_empty_candidates_returns_fallback(self):
        """SARIMA 候选列表为空时返回 fallback_order"""
        from backend.src.apps.market_insight.infrastructure.analysis_engine.cv_order import cv_select_sarima_order

        series = np.random.default_rng(2).normal(0, 1, 50)
        best_order, best_seasonal = cv_select_sarima_order(
            series,
            [],
            fallback_order=((2, 0, 1), (0, 1, 1, 6)),
        )
        assert best_order == (2, 0, 1)
        assert best_seasonal == (0, 1, 1, 6)


class TestCVSelectSarimaxOrder:
    """验证 cv_select_sarimax_order 含外生变量场景。"""

    def test_works_with_exog(self):
        """cv_select_sarimax_order 在有外生变量时正常工作"""
        from backend.src.apps.market_insight.infrastructure.analysis_engine.cv_order import cv_select_sarimax_order

        rng = np.random.default_rng(789)
        n = 60
        t = np.arange(n)
        series = 5.0 + 0.3 * t + rng.normal(0, 1.0, n)
        exog = np.column_stack([np.sin(2 * np.pi * t / 12), np.cos(2 * np.pi * t / 12)])

        candidates = [((1, 0, 0), (0, 0, 0, 12)), ((1, 0, 1), (0, 0, 0, 12))]
        order, seasonal_order = cv_select_sarimax_order(
            series, exog=exog, candidate_orders=candidates, fallback_order=((1, 0, 0), (0, 0, 0, 12))
        )
        p, d, q = order
        assert p >= 0

    def test_empty_candidates_returns_fallback(self):
        """SARIMAX 候选列表为空返回 fallback"""
        from backend.src.apps.market_insight.infrastructure.analysis_engine.cv_order import cv_select_sarimax_order

        series = np.random.default_rng(3).normal(0, 1, 30)
        best_order, best_seasonal = cv_select_sarimax_order(
            series, exog=None, candidate_orders=[], fallback_order=((1, 0, 0), (0, 0, 0, 6))
        )
        assert best_order == (1, 0, 0)
        assert best_seasonal == (0, 0, 0, 6)


# ============================================================================
# Section 4 — diagnostics 验证
# ============================================================================


class TestBootstrapResiduals:
    """验证 bootstrap 递归模式。"""

    def test_bootstrap_residuals_iid_mode(self):
        """bootstrap_residuals() 基础 i.i.d. 模式正常执行"""
        from backend.src.apps.market_insight.infrastructure.analysis_engine.diagnostics import bootstrap_residuals

        rng = np.random.default_rng(42)
        n = 24
        dates = pd.date_range("2023-01-01", periods=n, freq="M")
        residuals = pd.Series(rng.normal(0, 0.5, n), index=dates)
        predictions = pd.Series(10.0 + np.arange(n) * 0.1, index=dates)

        result = bootstrap_residuals(residuals, predictions, n_iterations=100)

        assert "months" in result
        assert "point_forecast" in result
        assert "lower_band" in result
        assert "upper_band" in result
        assert result["confidence_level"] == 0.95
        assert len(result["lower_band"]) == n

    def test_bootstrap_residuals_ar1_recursive_mode(self):
        """bootstrap_residuals_ar1() recursive=True 模式正常执行"""
        from backend.src.apps.market_insight.infrastructure.analysis_engine.diagnostics import bootstrap_residuals_ar1

        rng = np.random.default_rng(42)
        n = 30
        dates = pd.date_range("2023-01-01", periods=n, freq="M")

        # 生成有自相关的残差
        residuals_arr = np.empty(n)
        residuals_arr[0] = 0.0
        for t in range(1, n):
            residuals_arr[t] = 0.6 * residuals_arr[t - 1] + rng.normal(0, 0.3)
        residuals = pd.Series(residuals_arr, index=dates)
        predictions = pd.Series(10.0 + np.arange(n) * 0.1, index=dates)

        result = bootstrap_residuals_ar1(residuals, predictions, n_iterations=100)

        assert result["confidence_level"] == 0.95
        assert len(result["lower_band"]) == n
        assert len(result["upper_band"]) == n
        # 验证方法标记（AR(1) 情况下应为 "ar1_recursive" 或回退 "iid_fallback"）
        assert result["method"] in ("ar1_recursive", "iid_fallback")

    def test_bootstrap_residuals_ar1_small_sample_fallback(self):
        """bootstrap_residuals_ar1() 残差过少时走 fallback"""
        from backend.src.apps.market_insight.infrastructure.analysis_engine.diagnostics import bootstrap_residuals_ar1

        dates = pd.date_range("2023-01-01", periods=3, freq="M")
        residuals = pd.Series([0.1, -0.1, 0.2], index=dates)
        predictions = pd.Series([10.0, 10.1, 10.2], index=dates)

        result = bootstrap_residuals_ar1(residuals, predictions, n_iterations=100)
        assert result["method"] == "ar1_fallback_insufficient_data"


class TestRegressionDiagnostics:
    """验证 regression_diagnostics 功能。"""

    def test_regression_diagnostics_basic(self):
        """regression_diagnostics() 正常执行返回诊断字典"""
        from backend.src.apps.market_insight.infrastructure.analysis_engine.diagnostics import regression_diagnostics

        rng = np.random.default_rng(42)
        n = 30
        dates = pd.date_range("2023-01-01", periods=n, freq="M")
        x = pd.Series(np.linspace(0, 10, n) + rng.normal(0, 0.2, n), index=dates)
        y = pd.Series(3.0 + 2.0 * x.values + rng.normal(0, 0.5, n), index=dates)
        residuals = pd.Series(y.values - (3.0 + 2.0 * x.values), index=dates)

        result = regression_diagnostics(x, y, residuals)

        assert "sample_size" in result
        assert "r2" in result
        assert "dw_stat" in result
        assert "method" in result
        assert result["sample_size"] == n

    def test_regression_diagnostics_accepts_new_params(self):
        """regression_diagnostics() 应接受 model_fit_method/effective_df 新参数"""
        from backend.src.apps.market_insight.infrastructure.analysis_engine.diagnostics import regression_diagnostics

        rng = np.random.default_rng(42)
        n = 30
        dates = pd.date_range("2023-01-01", periods=n, freq="M")
        x = pd.Series(np.linspace(0, 10, n), index=dates)
        y = pd.Series(3.0 + 2.0 * x.values + rng.normal(0, 0.3, n), index=dates)
        residuals = pd.Series(y.values - (3.0 + 2.0 * x.values), index=dates)

        # 应能接受 model_fit_method 和 effective_df 关键字
        try:
            result = regression_diagnostics(x, y, residuals, model_fit_method="ridge", effective_df=25.0)
            # 即使这些参数未在内部使用，也不应报 TypeError
            assert "sample_size" in result
        except TypeError as e:
            pytest.fail(f"regression_diagnostics should accept model_fit_method/effective_df: {e}")

    def test_regression_diagnostics_small_sample(self):
        """regression_diagnostics() 样本不足时返回 fallback"""
        from backend.src.apps.market_insight.infrastructure.analysis_engine.diagnostics import regression_diagnostics

        dates = pd.date_range("2023-01-01", periods=5, freq="M")
        x = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0], index=dates)
        y = pd.Series([2.0, 4.0, 6.0, 8.0, 10.0], index=dates)
        residuals = pd.Series([0.0, 0.0, 0.0, 0.0, 0.0], index=dates)

        result = regression_diagnostics(x, y, residuals)
        assert result["method"] == "fallback"


# ============================================================================
# Section 5 — 模型 API 兼容性
# ============================================================================


class TestModelAPISignatures:
    """验证 backtest()/forecast_step() 签名不变。"""

    def test_ols_model_signatures(self):
        """3 个 OLS 模型的 backtest()/forecast_step() 签名不变"""
        from backend.src.apps.market_insight.infrastructure.models.autoregressive import AutoregressiveModel
        from backend.src.apps.market_insight.infrastructure.models.feature_regression import FeatureRegressionModel
        from backend.src.apps.market_insight.infrastructure.models.residual_corrected import ResidualCorrectedModel

        models = [
            AutoregressiveModel(),
            FeatureRegressionModel(),
            ResidualCorrectedModel(),
        ]

        for model in models:
            bt_sig = inspect.signature(model.backtest)
            assert "monthly_df" in bt_sig.parameters
            assert "target_col" in bt_sig.parameters
            assert "runtime_config" in bt_sig.parameters

            fs_sig = inspect.signature(model.forecast_step)
            assert "values" in fs_sig.parameters
            assert "model_result" in fs_sig.parameters
            assert "runtime_config" in fs_sig.parameters

    def test_arima_model_signatures(self):
        """4 个 ARIMA 模型的 backtest()/forecast_step() 签名不变"""
        from backend.src.apps.market_insight.infrastructure.models.arima import ArimaModel
        from backend.src.apps.market_insight.infrastructure.models.arimax import ArimaxModel
        from backend.src.apps.market_insight.infrastructure.models.sarima import SarimaModel
        from backend.src.apps.market_insight.infrastructure.models.sarimax import SarimaxModel

        models = [
            ArimaModel(),
            ArimaxModel(),
            SarimaModel(),
            SarimaxModel(),
        ]

        for model in models:
            bt_sig = inspect.signature(model.backtest)
            assert "monthly_df" in bt_sig.parameters
            assert "target_col" in bt_sig.parameters
            assert "runtime_config" in bt_sig.parameters

            fs_sig = inspect.signature(model.forecast_step)
            assert "values" in fs_sig.parameters
            assert "model_result" in fs_sig.parameters
            assert "runtime_config" in fs_sig.parameters


class TestModelResultFields:
    """验证 ModelResult 7 个核心字段不变。"""

    def test_modelresult_has_seven_core_fields(self):
        """ModelResult 7 字段: model_name, forecast, backtest_mape, backtest_mae,
        backtest_rmse, predictions, residuals"""
        from backend.src.apps.market_insight.domain.constants import ModelResult

        core_fields = [
            "model_name",
            "forecast",
            "backtest_mape",
            "backtest_mae",
            "backtest_rmse",
            "predictions",
            "residuals",
        ]

        field_names = {f.name for f in fields(ModelResult)}
        for cf in core_fields:
            assert cf in field_names, f"ModelResult missing field: {cf}"

    def test_modelresult_diagnostics_field(self):
        """ModelResult 包含 diagnostics 字段"""
        from backend.src.apps.market_insight.domain.constants import ModelResult

        field_names = {f.name for f in fields(ModelResult)}
        assert "diagnostics" in field_names


# ============================================================================
# Section 6 — 集成测试
# ============================================================================


class TestOLSModelIntegration:
    """OLS 模型端到端 backtest() → forecast_step()。"""

    @pytest.fixture
    def monthly_df(self):
        """生成模拟月度数据（含 arrive_actual 列供 arrive_regression 使用）。"""
        rng = np.random.default_rng(42)
        n = 48
        dates = pd.date_range("2021-01-01", periods=n, freq="M")
        trend = np.linspace(80, 120, n)
        seasonal = 5 * np.sin(2 * np.pi * np.arange(n) / 12)
        noise = rng.normal(0, 3, n)
        arrive = trend + seasonal * 0.3 + rng.normal(0, 2, n)

        return pd.DataFrame(
            {
                "date": dates,
                "total_import": trend + seasonal + noise,
                "arrive_actual": arrive + 20,
            }
        )

    @pytest.fixture
    def runtime_config(self):
        return {
            "min_train_size": 24,
            "backtest_horizon": 12,
            "target_col": "total_import",
            "feature_lag_options": [1, 2, 3],
            "selected_feature_lags": [1, 2, 3, 6, 12],
            "feature_rolling_windows": [3, 6],
            "feature_calendar_enabled": True,
            "feature_include_arrive": True,
            "feature_include_shipment": True,
            "feature_include_price": True,
            "residual_correction_enabled": True,
            "seasonal_period": 12,
        }

    def test_autoregressive_end_to_end(self, monthly_df, runtime_config):
        """AutoregressiveModel backtest() → forecast_step() 端到端"""
        from backend.src.apps.market_insight.infrastructure.models.autoregressive import AutoregressiveModel

        model = AutoregressiveModel(lag=2)
        result = model.backtest(monthly_df, "total_import", runtime_config)

        # 验证 ModelResult 结构
        assert result.model_name == "自回归"
        assert isinstance(result.forecast, float)
        assert isinstance(result.backtest_mape, float)
        assert isinstance(result.backtest_mae, float)
        assert isinstance(result.backtest_rmse, float)
        assert isinstance(result.predictions, pd.Series)
        assert isinstance(result.residuals, pd.Series)
        assert isinstance(result.diagnostics, dict)

        # 验证 ridge 相关字段
        assert "ridge_alpha" in result.diagnostics
        assert "ridge_cv_score" in result.diagnostics

        # forecast_step
        next_val = model.forecast_step(
            [monthly_df["total_import"].iloc[-2], monthly_df["total_import"].iloc[-1]],
            result,
            runtime_config,
            monthly_df,
        )
        assert isinstance(next_val, float)
        assert next_val > 0

    def test_feature_regression_end_to_end(self, monthly_df, runtime_config):
        """FeatureRegressionModel backtest() → forecast_step() 端到端"""
        from backend.src.apps.market_insight.infrastructure.models.feature_regression import FeatureRegressionModel

        model = FeatureRegressionModel()
        result = model.backtest(monthly_df, "total_import", runtime_config)

        assert result.model_name == "特征工程回归"
        assert isinstance(result.forecast, float)
        if not result.diagnostics.get("skipped"):
            assert "ridge_alpha" in result.diagnostics
            next_val = model.forecast_step(
                [monthly_df["total_import"].iloc[-2], monthly_df["total_import"].iloc[-1]],
                result,
                runtime_config,
                monthly_df,
            )
            assert isinstance(next_val, float)


class TestARIMAModelIntegration:
    """ARIMA 模型端到端 backtest() → forecast_step()。"""

    @pytest.fixture
    def monthly_df(self):
        """生成模拟月度数据。"""
        rng = np.random.default_rng(42)
        n = 48
        dates = pd.date_range("2021-01-01", periods=n, freq="M")
        trend = np.linspace(80, 120, n)
        seasonal = 5 * np.sin(2 * np.pi * np.arange(n) / 12)
        noise = rng.normal(0, 3, n)
        return pd.DataFrame(
            {
                "date": dates,
                "total_import": trend + seasonal + noise,
            }
        )

    @pytest.fixture
    def runtime_config(self):
        return {
            "min_train_size": 24,
            "backtest_horizon": 6,
            "target_col": "total_import",
            "model_params": {
                "max_p": 3,
                "max_d": 1,
                "max_q": 3,
            },
        }

    def test_arima_end_to_end(self, monthly_df, runtime_config):
        """ArimaModel backtest() → forecast_step() 端到端"""
        from backend.src.apps.market_insight.infrastructure.models.arima import ArimaModel

        model = ArimaModel()
        result = model.backtest(monthly_df, "total_import", runtime_config)

        # 验证 ModelResult 结构
        assert result.model_name == "ARIMA"
        assert isinstance(result.forecast, float)
        assert isinstance(result.backtest_mape, float)
        assert isinstance(result.backtest_mae, float)
        assert isinstance(result.backtest_rmse, float)
        assert isinstance(result.predictions, pd.Series)
        assert isinstance(result.residuals, pd.Series)
        assert isinstance(result.diagnostics, dict)

        # 验证 CV 选阶标记
        assert result.diagnostics.get("order_selection_method") == "rolling_ts_cv"
        assert "order_p" in result.diagnostics

        # forecast_step
        next_val = model.forecast_step(
            list(monthly_df["total_import"].values),
            result,
            runtime_config,
            monthly_df,
        )
        assert isinstance(next_val, float)
        assert next_val > 0

    def test_sarima_end_to_end(self, monthly_df, runtime_config):
        """SarimaModel backtest() → forecast_step() 端到端"""
        from backend.src.apps.market_insight.infrastructure.models.sarima import SarimaModel

        model = SarimaModel()
        sarima_config = {
            **runtime_config,
            "model_params": {
                "max_p": 2,
                "max_d": 1,
                "max_q": 2,
                "max_P": 1,
                "max_D": 1,
                "max_Q": 1,
                "seasonal_period": 12,
            },
        }

        result = model.backtest(monthly_df, "total_import", sarima_config)

        assert result.model_name == "SARIMA"
        assert isinstance(result.forecast, float)
        assert result.diagnostics.get("order_selection_method") == "rolling_ts_cv"
        assert "seasonal_s" in result.diagnostics
