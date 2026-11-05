"""iterative_forecast 三分类重构 单元测试

测试 A/B/C 三类模型的迭代预测行为：
- A 类（arima/bridge）：一次性外推，不产生负值
- B 类（ml/feature_regression/seasonal_regression/residual_regression/autoregressive）：递归预测不 retrain
- C 类（seasonal_baseline/moving_average/ensemble/regression）：行为不变
- 非负约束生效
- 回退开关 iterative_forecast_v2=False 走旧路径
- 预测值长度等于 horizon
"""

import numpy as np
import pandas as pd
import pytest

from backend.src.apps.market_insight.domain.constants import ModelResult
from backend.src.apps.market_insight.domain.models import _iterative_forecast_v1, iterative_forecast
from backend.src.apps.market_insight.domain.registry import insight_registry

# ── 测试 fixtures ──────────────────────────────────────────────────────────────


def _make_monthly_df(n: int = 36, target_col: str = "total_import", seed: int = 42) -> pd.DataFrame:
    """构造模拟月度数据。"""
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2020-01-01", periods=n, freq="ME")
    values = rng.normal(100, 15, n).clip(min=10)
    df = pd.DataFrame({"date": dates, target_col: values})
    # 添加 arrive_actual 列（用于 arrive_regression 等模型）
    df["arrive_actual"] = values * rng.uniform(0.8, 1.2, n)
    return df


def _make_model_result(model_key: str) -> ModelResult:
    """构造一个带有合理 diagnostics 的 ModelResult。"""
    name_map = insight_registry.get_name_map()
    label = name_map.get(model_key, model_key)

    diagnostics: dict = {
        "model_family": "test",
    }

    # 为 ARIMA 族模型添加必要参数
    if model_key in ("arima", "sarima", "arimax", "sarimax"):
        diagnostics.update(
            {
                "order_p": 1,
                "order_d": 0,
                "order_q": 0,
                "seasonal_P": 0,
                "seasonal_D": 0,
                "seasonal_Q": 0,
                "seasonal_s": 12,
                "exog_columns": [],
                "uses_autoregression": True,
                "coefficients": [],
            }
        )

    # 为 autoregressive 添加系数
    if model_key == "autoregressive":
        diagnostics.update(
            {
                "alpha": 10.0,
                "beta": 0.85,
                "uses_autoregression": True,
                "coefficients": [],
            }
        )

    return ModelResult(
        model_name=label,
        forecast=100.0,
        backtest_mape=5.0,
        backtest_mae=5.0,
        backtest_rmse=7.0,
        predictions=pd.Series(dtype=float),
        residuals=pd.Series(dtype=float),
        diagnostics=diagnostics,
    )


# ── 测试类 ────────────────────────────────────────────────────────────────────


class TestIterativeForecastV1Fallback:
    """回退开关测试"""

    def test_v1_fallback_switch(self):
        """iterative_forecast_v2=False 时走旧路径。"""
        df = _make_monthly_df(36)
        model = _make_model_result("sarima")
        config = {
            "target_col": "total_import",
            "iterative_forecast_v2": False,
            "min_train_size": 18,
            "seasonal_period": 12,
        }
        result = iterative_forecast(df, model, horizon=3, runtime_config=config)
        assert len(result) == 3
        # v1 应该产生 float 结果
        for v in result:
            assert isinstance(v, float)

    def test_v1_default_on_no_config(self):
        """无 runtime_config 时默认启用 v2。"""
        df = _make_monthly_df(36)
        model = _make_model_result("sarima")
        # v2 默认 True，A 类应走 forecast_direct
        result = iterative_forecast(df, model, horizon=3, runtime_config={})
        assert len(result) == 3
        for v in result:
            assert isinstance(v, float)


class TestClassAOneShot:
    """A 类模型：一次性外推测试"""

    @pytest.mark.parametrize("model_key", ["arima", "sarima", "sktime_bridge"])
    def test_forecast_length_equals_horizon(self, model_key):
        """A 类预测值长度等于 horizon。"""
        df = _make_monthly_df(48)
        model = _make_model_result(model_key)
        config = {
            "target_col": "total_import",
            "iterative_forecast_v2": True,
            "min_train_size": 18,
            "seasonal_period": 12,
        }
        for h in [1, 3, 6]:
            result = iterative_forecast(df, model, horizon=h, runtime_config=config)
            assert len(result) == h, f"{model_key} horizon={h} 预测长度应为 {h}，实际 {len(result)}"

    @pytest.mark.parametrize("model_key", ["arima", "sarima"])
    def test_nonnegative_output(self, model_key):
        """A 类不产生负值。"""
        df = _make_monthly_df(48)
        model = _make_model_result(model_key)
        config = {
            "target_col": "total_import",
            "iterative_forecast_v2": True,
            "min_train_size": 18,
            "seasonal_period": 12,
        }
        result = iterative_forecast(df, model, horizon=6, runtime_config=config)
        for v in result:
            assert v >= 0.0, f"{model_key} 产生了负值 {v}"

    def test_sarimax_direct_with_exog(self):
        """SARIMAX 一次性外推，有外生变量时也能正确运行。"""
        df = _make_monthly_df(48)
        # 添加额外列作为潜在外生变量
        df["extra_feature"] = df["total_import"] * 0.5 + np.random.default_rng(99).normal(0, 2, 48)
        model = _make_model_result("sarimax")
        model.diagnostics["exog_columns"] = ["extra_feature"]
        model.diagnostics["order_p"] = 1
        model.diagnostics["order_d"] = 0
        model.diagnostics["order_q"] = 0
        model.diagnostics["seasonal_P"] = 0
        model.diagnostics["seasonal_D"] = 0
        model.diagnostics["seasonal_Q"] = 0
        model.diagnostics["seasonal_s"] = 12
        config = {
            "target_col": "total_import",
            "iterative_forecast_v2": True,
            "min_train_size": 18,
            "seasonal_period": 12,
        }
        result = iterative_forecast(df, model, horizon=3, runtime_config=config)
        assert len(result) == 3
        for v in result:
            assert v >= 0.0


class TestClassBRecursiveNoRetrain:
    """B 类模型：递归预测不 retrain 测试"""

    @pytest.mark.parametrize("model_key", ["autoregressive"])
    def test_forecast_length_equals_horizon(self, model_key):
        """B 类预测值长度等于 horizon。"""
        df = _make_monthly_df(36)
        model = _make_model_result(model_key)
        config = {
            "target_col": "total_import",
            "iterative_forecast_v2": True,
            "min_train_size": 18,
            "seasonal_period": 12,
        }
        for h in [1, 3, 6]:
            result = iterative_forecast(df, model, horizon=h, runtime_config=config)
            assert len(result) == h

    def test_autoregressive_nonnegative(self):
        """自回归模型不产生负值。"""
        df = _make_monthly_df(36)
        model = _make_model_result("autoregressive")
        config = {
            "target_col": "total_import",
            "iterative_forecast_v2": True,
            "min_train_size": 18,
            "seasonal_period": 12,
        }
        result = iterative_forecast(df, model, horizon=6, runtime_config=config)
        for v in result:
            assert v >= 0.0

    def test_feature_regression_nonnegative(self):
        """特征工程回归模型不产生负值。"""
        df = _make_monthly_df(36)
        model = _make_model_result("feature_regression")
        config = {
            "target_col": "total_import",
            "iterative_forecast_v2": True,
            "min_train_size": 18,
            "seasonal_period": 12,
        }
        result = iterative_forecast(df, model, horizon=3, runtime_config=config)
        assert len(result) == 3
        for v in result:
            assert v >= 0.0

    def test_seasonal_trend_nonnegative(self):
        """季节趋势模型不产生负值。"""
        df = _make_monthly_df(36)
        model = _make_model_result("seasonal_trend")
        config = {
            "target_col": "total_import",
            "iterative_forecast_v2": True,
            "min_train_size": 18,
            "seasonal_period": 12,
        }
        result = iterative_forecast(df, model, horizon=3, runtime_config=config)
        assert len(result) == 3
        for v in result:
            assert v >= 0.0


class TestClassCUnchanged:
    """C 类模型：行为不变测试"""

    @pytest.mark.parametrize("model_key", ["seasonal_naive", "rolling_mean"])
    def test_forecast_length_equals_horizon(self, model_key):
        """C 类预测值长度等于 horizon。"""
        df = _make_monthly_df(36)
        model = _make_model_result(model_key)
        config = {
            "target_col": "total_import",
            "iterative_forecast_v2": True,
            "min_train_size": 18,
            "seasonal_period": 12,
            "rolling_mean_window": 3,
        }
        for h in [1, 3, 6]:
            result = iterative_forecast(df, model, horizon=h, runtime_config=config)
            assert len(result) == h

    @pytest.mark.parametrize("model_key", ["seasonal_naive", "rolling_mean"])
    def test_nonnegative_output(self, model_key):
        """C 类不产生负值。"""
        df = _make_monthly_df(36)
        model = _make_model_result(model_key)
        config = {
            "target_col": "total_import",
            "iterative_forecast_v2": True,
            "min_train_size": 18,
            "seasonal_period": 12,
            "rolling_mean_window": 3,
        }
        result = iterative_forecast(df, model, horizon=6, runtime_config=config)
        for v in result:
            assert v >= 0.0, f"{model_key} 产生了负值 {v}"

    def test_hybrid_ensemble(self):
        """混合集成模型归类为 C 类。"""
        df = _make_monthly_df(48)
        model = _make_model_result("hybrid_ensemble")
        config = {
            "target_col": "total_import",
            "iterative_forecast_v2": True,
            "min_train_size": 18,
            "seasonal_period": 12,
        }
        result = iterative_forecast(df, model, horizon=3, runtime_config=config)
        assert len(result) == 3

    def test_arrive_regression(self):
        """到港回归模型归类为 C 类。"""
        df = _make_monthly_df(36)
        model = _make_model_result("arrive_regression")
        config = {
            "target_col": "total_import",
            "iterative_forecast_v2": True,
            "min_train_size": 18,
            "seasonal_period": 12,
        }
        result = iterative_forecast(df, model, horizon=3, runtime_config=config)
        assert len(result) == 3


class TestNonnegativeClamping:
    """非负约束测试"""

    def test_clamping_on_negative_series(self):
        """即使数据中包含极低值，输出也不为负。"""
        df = _make_monthly_df(36)
        # 将最后几期设为极小值，模拟可能出现负预测的场景
        df.loc[df.index[-3:], "total_import"] = 1.0
        model = _make_model_result("sarima")
        config = {
            "target_col": "total_import",
            "iterative_forecast_v2": True,
            "min_train_size": 18,
            "seasonal_period": 12,
        }
        result = iterative_forecast(df, model, horizon=6, runtime_config=config)
        for v in result:
            assert v >= 0.0, f"非负约束失效：{v}"


class TestV1V2Consistency:
    """v1/v2 一致性测试"""

    def test_v1_still_works(self):
        """v1 路径仍然可用。"""
        df = _make_monthly_df(36)
        model = _make_model_result("seasonal_naive")
        config = {
            "target_col": "total_import",
            "iterative_forecast_v2": False,
            "min_train_size": 18,
            "seasonal_period": 12,
        }
        result_v1 = _iterative_forecast_v1(df, model, horizon=3, runtime_config=config)
        assert len(result_v1) == 3

    def test_v2_same_signature(self):
        """v2 保持与 v1 相同的函数签名。"""
        import inspect

        sig_v1 = inspect.signature(_iterative_forecast_v1)
        sig_v2 = inspect.signature(iterative_forecast)
        # 参数名和顺序应一致
        assert list(sig_v1.parameters.keys()) == list(sig_v2.parameters.keys())


class TestEdgeCases:
    """边界情况测试"""

    def test_horizon_zero(self):
        """horizon=0 返回空列表。"""
        df = _make_monthly_df(36)
        model = _make_model_result("sarima")
        config = {
            "target_col": "total_import",
            "iterative_forecast_v2": True,
            "min_train_size": 18,
            "seasonal_period": 12,
        }
        result = iterative_forecast(df, model, horizon=0, runtime_config=config)
        assert len(result) == 0

    def test_unknown_model_falls_back(self):
        """未知模型回退到 v1。"""
        df = _make_monthly_df(36)
        # 构造一个不在注册表中的 model
        unknown_model = ModelResult(
            model_name="unknown_model_xyz",
            forecast=100.0,
            backtest_mape=5.0,
            backtest_mae=5.0,
            backtest_rmse=7.0,
            predictions=pd.Series(dtype=float),
            residuals=pd.Series(dtype=float),
            diagnostics={},
        )
        config = {
            "target_col": "total_import",
            "iterative_forecast_v2": True,
            "min_train_size": 18,
            "seasonal_period": 12,
        }
        result = iterative_forecast(df, unknown_model, horizon=3, runtime_config=config)
        assert len(result) == 3
        # 回退路径应返回 persistence 预测（所有值相同）
        assert all(v == result[0] for v in result)
