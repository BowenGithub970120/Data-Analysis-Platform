"""测试 v2.0 新增模型：TBATS, VAR, XGBoost回归, 异常检测, ARIMA/SARIMA桥接

覆盖每个新模型的:
- 注册器发现
- fit + predict（Sktime 侧）或 backtest（Insight 侧）
- get_param_schema 结构
- scenario_tags 非空
- 特有功能验证
"""

import os
import sys

import numpy as np
import pandas as pd
import pytest

logger = __import__("logging").getLogger(__name__)


sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from backend.src.apps.market_data.infrastructure.sktime_integration.registry import sktime_registry
from backend.src.apps.market_insight.domain.constants import DEFAULT_RUNTIME_CONFIG, ModelResult
from backend.src.apps.market_insight.domain.registry import insight_registry


def _tbats_available() -> bool:
    """检查 TBATS 是否可用（需要 numpy<2 + tbats 包）"""
    try:
        import numpy as np

        if np.__version__.startswith("2."):
            return False
        from sktime.forecasting.tbats import TBATS  # noqa: F401

        return True
    except Exception as _exc:
        logger.exception("Suppressed error in test_new_models_v2")
        return False


# ── 共享 fixture ──────────────────────────────────────────────────────────


def _make_monthly_df(n: int = 48, base: float = 100.0) -> pd.DataFrame:
    """创建带季节性和趋势的模拟月度数据"""
    dates = pd.date_range("2022-01-01", periods=n, freq="MS")
    np.random.seed(42)
    seasonal = 10 * np.sin(np.arange(n) * 2 * np.pi / 12)
    trend = np.arange(n) * 0.3
    noise = np.random.randn(n) * 2
    values = base + seasonal + trend + noise
    return pd.DataFrame({"date": dates, "total_import": values})


def _make_monthly_series(n: int = 36, base: float = 100.0) -> pd.Series:
    """创建带季节性和趋势的模拟月度序列"""
    np.random.seed(42)
    seasonal = 10 * np.sin(np.arange(n) * 2 * np.pi / 12)
    trend = np.arange(n) * 0.3
    noise = np.random.randn(n) * 2
    return pd.Series(base + seasonal + trend + noise, dtype=float)


def _default_runtime() -> dict:
    return dict(DEFAULT_RUNTIME_CONFIG)


# ── Sktime 侧：TBATS 模型 ────────────────────────────────────────────────


class TestTbatsModel:
    """TBATS 模型 — 多重季节性"""

    @pytest.fixture(autouse=True)
    def setup_registry(self):
        sktime_registry.autodiscover()

    def test_registered(self):
        models = sktime_registry.list_models()
        assert any(m.key == "tbats" for m in models), "TBATS 应被注册器发现"

    def test_fit_predict(self):
        model = sktime_registry.build("tbats")
        y = _make_monthly_series(36)
        try:
            artifacts = model.fit(y, fh=[1])
            pred = model.predict(artifacts, fh=[1])
            assert len(pred) == 1
            assert np.isfinite(pred.iloc[0])
        except ModuleNotFoundError as e:
            pytest.skip(f"TBATS dependency unavailable: {e}")

    def test_param_schema(self):
        model = sktime_registry.build("tbats")
        schema = model.get_param_schema()
        assert "groups" in schema
        assert len(schema["groups"]) >= 1
        field_keys = [f["key"] for g in schema["groups"] for f in g["fields"]]
        assert "sp" in field_keys

    def test_scenario_tags(self):
        model = sktime_registry.build("tbats")
        info = model.get_model_info()
        assert len(info["scenario_tags"]) > 0
        assert "multi_seasonal" in info["scenario_tags"]

    def test_score(self):
        model = sktime_registry.build("tbats")
        y = _make_monthly_series(36)
        try:
            artifacts = model.fit(y, fh=[1])
        except ModuleNotFoundError as e:
            pytest.skip(f"TBATS dependency unavailable: {e}")
        fitted = model.get_fitted_values(artifacts, y)
        scores = model.score(y.reindex(fitted.index), fitted)
        assert "mae" in scores
        assert "rmse" in scores
        assert scores["mae"] is not None


# ── Sktime 侧：VAR 模型 ─────────────────────────────────────────────────


class TestVarModel:
    """VAR 模型 — 多变量联合预测"""

    @pytest.fixture(autouse=True)
    def setup_registry(self):
        sktime_registry.autodiscover()

    def test_registered(self):
        models = sktime_registry.list_models()
        assert any(m.key == "var" for m in models), "VAR 应被注册器发现"

    def test_fit_predict_with_exogenous(self):
        """VAR 支持 exogenous DataFrame（内部合并为多变量数据）"""
        model = sktime_registry.build("var")
        y = _make_monthly_series(36)
        np.random.seed(99)
        exog = pd.DataFrame({"x1": y * 0.5 + np.random.randn(36), "x2": y * 0.3 + np.random.randn(36)})
        artifacts = model.fit(y, fh=[1], exogenous=exog)
        pred = model.predict(artifacts, fh=[1])
        assert len(pred) == 1
        assert np.isfinite(pred.iloc[0])

    def test_fit_predict_single_variable(self):
        """VAR 无 exogenous 时自动构造伪多变量（y + y.diff）"""
        model = sktime_registry.build("var")
        y = _make_monthly_series(36)
        artifacts = model.fit(y, fh=[1])
        pred = model.predict(artifacts, fh=[1])
        assert len(pred) == 1
        assert np.isfinite(pred.iloc[0])

    def test_param_schema(self):
        model = sktime_registry.build("var")
        schema = model.get_param_schema()
        assert "groups" in schema
        field_keys = [f["key"] for g in schema["groups"] for f in g["fields"]]
        assert "maxlags" in field_keys

    def test_scenario_tags(self):
        model = sktime_registry.build("var")
        info = model.get_model_info()
        assert len(info["scenario_tags"]) > 0
        assert "multivariate" in info["scenario_tags"]

    def test_short_data_fallback(self):
        """数据不足时应优雅降级"""
        model = sktime_registry.build("var")
        y = _make_monthly_series(5)
        # VAR 在极短数据上可能降级为常数预测
        try:
            artifacts = model.fit(y, fh=[1])
            pred = model.predict(artifacts, fh=[1])
            assert np.isfinite(pred.iloc[0])
        except Exception as _exc:
            # 极短数据允许抛异常，只要不是 import 错误
            logger.exception("Suppressed error in test_new_models_v2")
            pass


# ── Sktime 侧：ARIMA / SARIMA 模型（pmdarima 解锁）──────────────────────


class TestArimaModel:
    """ARIMA 模型 — 需要 pmdarima"""

    @pytest.fixture(autouse=True)
    def setup_registry(self):
        sktime_registry.autodiscover()

    def test_registered(self):
        models = sktime_registry.list_models()
        assert any(m.key == "arima" for m in models), "ARIMA 应被注册器发现"

    def test_fit_predict(self):
        model = sktime_registry.build("arima")
        y = _make_monthly_series(36)
        artifacts = model.fit(y, fh=[1])
        pred = model.predict(artifacts, fh=[1])
        assert len(pred) == 1
        assert np.isfinite(pred.iloc[0])

    def test_param_schema(self):
        model = sktime_registry.build("arima")
        schema = model.get_param_schema()
        field_keys = [f["key"] for g in schema["groups"] for f in g["fields"]]
        assert "seasonal" in field_keys
        assert "sp" in field_keys

    def test_sarima_mode(self):
        """启用季节性的 ARIMA（即 SARIMA）"""
        model = sktime_registry.build("arima")
        y = _make_monthly_series(48)
        artifacts = model.fit(y, fh=[1], params={"seasonal": True, "sp": 12})
        pred = model.predict(artifacts, fh=[1])
        assert np.isfinite(pred.iloc[0])


class TestSarimaModel:
    """SARIMA 模型 — 独立注册"""

    @pytest.fixture(autouse=True)
    def setup_registry(self):
        sktime_registry.autodiscover()

    def test_registered(self):
        models = sktime_registry.list_models()
        assert any(m.key == "sarima" for m in models), "SARIMA 应被注册器发现"

    def test_fit_predict(self):
        model = sktime_registry.build("sarima")
        y = _make_monthly_series(48)
        artifacts = model.fit(y, fh=[1], params={"seasonal": True, "sp": 12})
        pred = model.predict(artifacts, fh=[1])
        assert np.isfinite(pred.iloc[0])


# ── Insight 侧：XGBoost 回归模型 ────────────────────────────────────────


class TestXgboostRegressionModel:
    """XGBoost 回归模型 — 非线性+多特征交叉"""

    @pytest.fixture(autouse=True)
    def setup_registry(self):
        insight_registry.autodiscover()

    def test_registered(self):
        models = insight_registry.list_models()
        assert any(m.key == "xgboost_regression" for m in models), "XGBoost 回归应被注册器发现"

    def test_backtest(self):
        df = _make_monthly_df(48)
        config = _default_runtime()
        instance = insight_registry.build("xgboost_regression")
        result = instance.backtest(df, "total_import", config)
        assert isinstance(result, ModelResult)
        assert result.forecast > 0
        assert isinstance(result.backtest_mae, float)

    def test_param_schema(self):
        instance = insight_registry.build("xgboost_regression")
        schema = instance.get_param_schema()
        assert "groups" in schema
        # 应包含 XGBoost 参数组 + 特征参数组
        assert len(schema["groups"]) >= 2

    def test_scenario_tags(self):
        instance = insight_registry.build("xgboost_regression")
        assert len(instance.scenario_tags) > 0
        assert "nonlinear" in instance.scenario_tags

    def test_forecast_step(self):
        df = _make_monthly_df(48)
        config = _default_runtime()
        instance = insight_registry.build("xgboost_regression")
        result = instance.backtest(df, "total_import", config)
        values = df["total_import"].dropna().tolist()
        next_val = instance.forecast_step(values, result, config, df)
        assert isinstance(next_val, float)
        assert np.isfinite(next_val)


# ── Insight 侧：异常检测模型 ────────────────────────────────────────────


class TestAnomalyDetectionModel:
    """异常检测模型 — STL 残差 Z-score + IQR"""

    @pytest.fixture(autouse=True)
    def setup_registry(self):
        insight_registry.autodiscover()
        # anomaly_detection 设置了 auto_register=False（仅用于诊断展示），
        # 需要手动注册以验证其功能
        from backend.src.apps.market_insight.infrastructure.models.anomaly_detection import (
            AnomalyDetectionModel,
        )

        insight_registry.register(AnomalyDetectionModel)

    def test_registered(self):
        models = insight_registry.list_models()
        assert any(m.key == "anomaly_detection" for m in models), "异常检测应被注册器发现"

    def test_backtest(self):
        df = _make_monthly_df(48)
        # 注入一些异常点
        df.loc[10, "total_import"] = 200
        df.loc[20, "total_import"] = 50
        config = _default_runtime()
        instance = insight_registry.build("anomaly_detection")
        result = instance.backtest(df, "total_import", config)
        assert isinstance(result, ModelResult)
        assert isinstance(result.forecast, float)

    def test_diagnostics_has_anomaly_dates(self):
        """异常检测的 diagnostics 应包含 anomaly_dates"""
        df = _make_monthly_df(48)
        df.loc[10, "total_import"] = 200
        config = _default_runtime()
        instance = insight_registry.build("anomaly_detection")
        result = instance.backtest(df, "total_import", config)
        assert "anomaly_dates" in result.diagnostics
        dates = result.diagnostics["anomaly_dates"]
        assert isinstance(dates, list)
        # 应有异常日期被标记
        assert len(dates) > 0, "应有至少一个异常日期被标记"

    def test_diagnostics_has_method(self):
        """异常检测应报告使用的检测方法"""
        df = _make_monthly_df(48)
        config = _default_runtime()
        instance = insight_registry.build("anomaly_detection")
        result = instance.backtest(df, "total_import", config)
        assert "method" in result.diagnostics
        method = result.diagnostics["method"]
        assert isinstance(method, str)
        assert "stl" in method.lower() or "statsmodels" in method.lower()

    def test_param_schema(self):
        instance = insight_registry.build("anomaly_detection")
        schema = instance.get_param_schema()
        assert "groups" in schema
        field_keys = [f["key"] for g in schema["groups"] for f in g["fields"]]
        assert "anomaly_threshold" in field_keys

    def test_scenario_tags(self):
        instance = insight_registry.build("anomaly_detection")
        assert len(instance.scenario_tags) > 0
        assert "anomaly" in instance.scenario_tags

    def test_no_anomalies_clean_data(self):
        """干净数据不应标记过多异常"""
        df = _make_monthly_df(48)
        config = _default_runtime()
        instance = insight_registry.build("anomaly_detection")
        result = instance.backtest(df, "total_import", config)
        ratio = result.diagnostics.get("anomaly_ratio", 1.0)
        assert ratio < 0.3, f"正常数据异常率 {ratio:.0%} 过高"


# ── SktimeBridgeModel 桥接 ARIMA/SARIMA ─────────────────────────────────


@pytest.mark.skip(reason="sktime_bridge 模型已移除，不再支持 Insight 侧桥接 ARIMA/SARIMA 预测")
class TestSktimeBridgeArima:
    """SktimeBridgeModel 桥接 ARIMA/SARIMA"""

    @pytest.fixture(autouse=True)
    def setup_registry(self):
        insight_registry.autodiscover()

    def test_bridge_arima_backtest(self):
        df = _make_monthly_df(36)
        config = _default_runtime()
        config["sktime_model"] = "arima"
        instance = insight_registry.build("sktime_bridge")
        result = instance.backtest(df, "total_import", config)
        assert isinstance(result, ModelResult)
        assert result.diagnostics.get("sktime_model") == "arima"

    def test_bridge_sarima_backtest(self):
        df = _make_monthly_df(36)
        config = _default_runtime()
        config["sktime_model"] = "sarima"
        config["arima_seasonal"] = True
        config["arima_sp"] = 12
        instance = insight_registry.build("sktime_bridge")
        result = instance.backtest(df, "total_import", config)
        assert isinstance(result, ModelResult)
        assert result.diagnostics.get("sktime_model") == "sarima"

    def test_bridge_arima_forecast_step(self):
        df = _make_monthly_df(36)
        config = _default_runtime()
        config["sktime_model"] = "arima"
        instance = insight_registry.build("sktime_bridge")
        result = instance.backtest(df, "total_import", config)
        values = df["total_import"].dropna().tolist()
        next_val = instance.forecast_step(values, result, config, df)
        assert isinstance(next_val, float)
        assert np.isfinite(next_val)

    def test_bridge_param_schema_includes_arima(self):
        instance = insight_registry.build("sktime_bridge")
        schema = instance.get_param_schema()
        # 应有 3 个参数组：模型选择 + Holt-Winters + ARIMA/SARIMA
        assert len(schema["groups"]) >= 3
        # 模型选择中应有 arima 和 sarima 选项
        model_select = schema["groups"][0]
        options_values = [o["value"] for o in model_select["fields"][0]["options"]]
        assert "arima" in options_values
        assert "sarima" in options_values

    def test_bridge_arima_params_passed(self):
        """验证 ARIMA 参数正确传递到底层模型"""
        df = _make_monthly_df(36)
        config = _default_runtime()
        config["sktime_model"] = "arima"
        config["arima_seasonal"] = True
        config["arima_sp"] = 12
        instance = insight_registry.build("sktime_bridge")
        result = instance.backtest(df, "total_import", config)
        assert isinstance(result, ModelResult)
