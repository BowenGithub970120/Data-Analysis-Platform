"""market_insight domain 层实体与值对象测试

覆盖 domain/constants.py、domain/registry.py 中的数据结构与工具函数。
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from backend.src.apps.market_insight.domain.constants import (
    BOTTOM_UP_COUNTRIES,
    BOTTOM_UP_COUNTRY_LABELS,
    COUNTRY_CONFIG,
    COUNTRY_LABELS,
    COUNTRY_ORDER,
    DEFAULT_RUNTIME_CONFIG,
    ModelResult,
    SeriesDiagnostics,
    TopDownBenchmarkResult,
    _json_safe,
)
from backend.src.apps.market_insight.domain.registry import (
    BaseInsightModel,
    InsightRegistry,
    RegisteredInsightModel,
    build_available_models,
    get_insight_name_map,
    insight_registry,
)

# ── ModelResult ──────────────────────────────────────────────────────────────


class TestModelResult:
    """ModelResult dataclass 测试"""

    def test_create_with_required_fields(self):
        """仅提供必填字段时，可选字段应使用默认值。"""
        result = ModelResult(
            model_name="arima",
            forecast=100.0,
            backtest_mape=5.0,
            backtest_mae=3.0,
            backtest_rmse=4.0,
            predictions=pd.Series([1, 2, 3]),
            residuals=pd.Series([0.1, -0.1]),
            diagnostics={"key": "value"},
        )
        assert result.model_name == "arima"
        assert result.forecast == 100.0
        assert result.status == "success"
        assert result.degraded is False
        assert result.error_message is None
        assert result.close_runner_up is None
        assert result.cv_mape_gap is None

    def test_create_with_optional_fields(self):
        """提供可选字段时应正确赋值。"""
        result = ModelResult(
            model_name="sarima",
            forecast=200.0,
            backtest_mape=8.0,
            backtest_mae=5.0,
            backtest_rmse=7.0,
            predictions=pd.Series(dtype=float),
            residuals=pd.Series(dtype=float),
            diagnostics={},
            status="failed",
            degraded=True,
            error_message="boom",
            close_runner_up="arima",
            cv_mape_gap=1.5,
        )
        assert result.status == "failed"
        assert result.degraded is True
        assert result.error_message == "boom"
        assert result.close_runner_up == "arima"
        assert result.cv_mape_gap == 1.5

    def test_backtest_segment_mape_default_none(self):
        """backtest_segment_mape 默认应为 None。"""
        result = ModelResult(
            model_name="x",
            forecast=0.0,
            backtest_mape=0.0,
            backtest_mae=0.0,
            backtest_rmse=0.0,
            predictions=pd.Series(dtype=float),
            residuals=pd.Series(dtype=float),
            diagnostics={},
        )
        assert result.backtest_segment_mape is None
        assert result.backtest_trend_signal is None


# ── SeriesDiagnostics ────────────────────────────────────────────────────────


class TestSeriesDiagnostics:
    """SeriesDiagnostics dataclass 测试"""

    def test_create_instance(self):
        diag = SeriesDiagnostics(
            name="总进口量",
            sample_size=30,
            mean=12000.0,
            std=1500.0,
            cv=0.125,
            yoy_volatility=0.08,
            level_autocorr_1=0.6,
            diff_autocorr_1=0.1,
            trend_slope=50.0,
            trend_r2=0.85,
            approx_stationary=False,
        )
        assert diag.name == "总进口量"
        assert diag.sample_size == 30
        assert diag.approx_stationary is False


# ── TopDownBenchmarkResult ───────────────────────────────────────────────────


class TestTopDownBenchmarkResult:
    """TopDownBenchmarkResult dataclass 测试"""

    def test_default_values(self):
        """默认构造时应使用预设默认值。"""
        result = TopDownBenchmarkResult()
        assert result.target_col == "total_import"
        assert result.model is None
        assert result.total_forecast is None
        assert result.status == "pending"
        assert result.error_message is None
        assert result.forecast_timeline == []
        assert result.all_models == []

    def test_failed_status(self):
        result = TopDownBenchmarkResult(status="failed", error_message="timeout")
        assert result.status == "failed"
        assert result.error_message == "timeout"

    def test_custom_target_col(self):
        result = TopDownBenchmarkResult(target_col="arrive_actual")
        assert result.target_col == "arrive_actual"


# ── 国家配置常量 ──────────────────────────────────────────────────────────────


class TestCountryConfig:
    """国家配置常量一致性测试"""

    def test_country_config_keys(self):
        """COUNTRY_CONFIG 应包含 7 个国家。"""
        expected = {
            "brazil",
            "argentina",
            "uruguay",
            "australia",
            "new_zealand",
            "usa",
            "other_countries",
        }
        assert set(COUNTRY_CONFIG.keys()) == expected

    def test_country_config_has_labels(self):
        """每个国家配置都应包含 label 和 label_en。"""
        for key, cfg in COUNTRY_CONFIG.items():
            assert "label" in cfg, f"{key} 缺少 label"
            assert "label_en" in cfg, f"{key} 缺少 label_en"
            assert cfg["label"], f"{key} 的 label 为空"

    def test_real_country_keys_excludes_other(self):
        """REAL_COUNTRY_KEYS 不应包含 other_countries。"""
        from backend.src.apps.market_insight.domain.constants import REAL_COUNTRY_KEYS

        assert "other_countries" not in REAL_COUNTRY_KEYS
        assert len(REAL_COUNTRY_KEYS) == 6

    def test_country_order_matches_config(self):
        """COUNTRY_ORDER 应等于 COUNTRY_CONFIG 的键列表。"""
        assert list(COUNTRY_CONFIG.keys()) == COUNTRY_ORDER

    def test_bottom_up_countries_matches_config(self):
        """BOTTOM_UP_COUNTRIES 应等于 COUNTRY_CONFIG 的键列表。"""
        assert list(COUNTRY_CONFIG.keys()) == BOTTOM_UP_COUNTRIES

    def test_country_labels_includes_total(self):
        """COUNTRY_LABELS 应额外包含 total_import。"""
        assert "total_import" in COUNTRY_LABELS
        assert COUNTRY_LABELS["total_import"] == "总计"
        assert "brazil" in COUNTRY_LABELS

    def test_bottom_up_country_labels_consistent(self):
        """BOTTOM_UP_COUNTRY_LABELS 应与 COUNTRY_CONFIG 的 label 一致。"""
        for key, cfg in COUNTRY_CONFIG.items():
            assert BOTTOM_UP_COUNTRY_LABELS[key] == cfg["label"]


# ── DEFAULT_RUNTIME_CONFIG ───────────────────────────────────────────────────


class TestDefaultRuntimeConfig:
    """默认运行时配置测试"""

    def test_contains_core_keys(self):
        """DEFAULT_RUNTIME_CONFIG 应包含核心配置键。"""
        required_keys = {
            "min_train_size",
            "seasonal_period",
            "residual_correction_enabled",
            "ensemble_max_models",
            "version_retention_limit",
            "available_horizons",
            "available_history_windows",
        }
        assert required_keys.issubset(DEFAULT_RUNTIME_CONFIG.keys())

    def test_available_horizons_within_range(self):
        horizons = DEFAULT_RUNTIME_CONFIG["available_horizons"]
        assert all(isinstance(h, int) for h in horizons)
        assert all(h >= 1 for h in horizons)

    def test_ensemble_max_models_range(self):
        assert isinstance(DEFAULT_RUNTIME_CONFIG["ensemble_max_models"], int)
        assert DEFAULT_RUNTIME_CONFIG["ensemble_max_models"] >= 2


# ── _json_safe ───────────────────────────────────────────────────────────────


class TestJsonSafe:
    """_json_safe 工具函数测试"""

    def test_nan_float_becomes_none(self):
        assert _json_safe(float("nan")) is None

    def test_numpy_nan_becomes_none(self):
        assert _json_safe(np.nan) is None

    def test_regular_float(self):
        assert _json_safe(3.14) == 3.14

    def test_numpy_float(self):
        assert _json_safe(np.float64(2.5)) == 2.5

    def test_int_passthrough(self):
        assert _json_safe(42) == 42
        assert _json_safe(np.int64(7)) == 7

    def test_timestamp_formatted(self):
        ts = pd.Timestamp("2024-06-15")
        assert _json_safe(ts) == "2024-06-15"

    def test_dict_recursive(self):
        result = _json_safe({"a": float("nan"), "b": 1})
        assert result == {"a": None, "b": 1}

    def test_list_recursive(self):
        result = _json_safe([float("nan"), 1, "x"])
        assert result == [None, 1, "x"]

    def test_string_passthrough(self):
        assert _json_safe("hello") == "hello"

    def test_none_passthrough(self):
        assert _json_safe(None) is None

    def test_nested_structure(self):
        data = {
            "values": [np.float64(1.0), float("nan")],
            "meta": {"count": np.int32(5)},
        }
        result = _json_safe(data)
        assert result == {"values": [1.0, None], "meta": {"count": 5}}


# ── Registry: BaseInsightModel ───────────────────────────────────────────────


class TestBaseInsightModel:
    """BaseInsightModel 抽象基类测试"""

    def test_cannot_instantiate_directly(self):
        """BaseInsightModel 是抽象类，不能直接实例化。"""
        with pytest.raises(TypeError):
            BaseInsightModel()  # type: ignore[abstract]

    def test_default_class_attributes(self):
        """子类未覆盖时应使用基类默认属性。"""

        class _DummyModel(BaseInsightModel):
            model_key = "dummy"
            label = "Dummy"
            auto_register = False

            def backtest(self, monthly_df, target_col, runtime_config):
                ...

            def forecast_step(self, values, model_result, runtime_config, monthly_df):
                ...

        assert _DummyModel.model_key == "dummy"
        assert _DummyModel.label == "Dummy"
        assert _DummyModel.category == "general"
        assert _DummyModel.uses_autoregression is False
        assert _DummyModel.auto_register is False

    def test_get_model_info(self):
        class _InfoModel(BaseInsightModel):
            model_key = "info_test"
            label = "Info Test"
            category = "regression"
            description = "test desc"
            auto_register = False

            def backtest(self, monthly_df, target_col, runtime_config):
                ...

            def forecast_step(self, values, model_result, runtime_config, monthly_df):
                ...

        info = _InfoModel.get_model_info()
        assert info["key"] == "info_test"
        assert info["label"] == "Info Test"
        assert info["category"] == "regression"
        assert info["description"] == "test desc"

    def test_get_param_schema_default(self):
        class _SchemaModel(BaseInsightModel):
            model_key = "schema_test"
            auto_register = False

            def backtest(self, monthly_df, target_col, runtime_config):
                ...

            def forecast_step(self, values, model_result, runtime_config, monthly_df):
                ...

        schema = _SchemaModel.get_param_schema()
        assert schema == {"groups": []}

    def test_is_eligible_default_true(self):
        class _EligibleModel(BaseInsightModel):
            model_key = "elig_test"
            auto_register = False

            def backtest(self, monthly_df, target_col, runtime_config):
                ...

            def forecast_step(self, values, model_result, runtime_config, monthly_df):
                ...

        instance = _EligibleModel()
        assert instance.is_eligible(pd.DataFrame(), "col", {}) is True

    def test_fallback_recursive(self):
        """_fallback_recursive 应逐步调用 forecast_step。"""

        class _RecursiveModel(BaseInsightModel):
            model_key = "rec_test"
            auto_register = False

            def backtest(self, monthly_df, target_col, runtime_config):
                ...

            def forecast_step(self, values, model_result, runtime_config, monthly_df):
                return float(len(values))

        instance = _RecursiveModel()
        outputs = instance._fallback_recursive([10.0, 20.0], None, {}, pd.DataFrame(), horizon=3)
        assert len(outputs) == 3
        # 每步 values 长度递增：初始 len=2 → 2.0, 然后 len=3 → 3.0, 然后 len=4 → 4.0
        assert outputs == [2.0, 3.0, 4.0]


# ── Registry: InsightRegistry ────────────────────────────────────────────────


class TestInsightRegistry:
    """InsightRegistry 注册器测试"""

    def test_registered_insight_model_dataclass(self):
        """RegisteredInsightModel dataclass 应有默认值。"""
        entry = RegisteredInsightModel(key="k", label="l", category="c", description="d", uses_autoregression=False, requires_exogenous="")
        assert entry.auto_register is True
        assert entry.lifecycle == "stable"
        assert entry.scenario_tags == []
        assert entry.model_cls is None

    def test_registry_register_and_get(self):
        """手动注册模型后应可通过 get 获取。"""
        registry = InsightRegistry()

        class _TestModel(BaseInsightModel):
            model_key = "test_reg_model"
            label = "Test Reg Model"
            auto_register = True

            def backtest(self, monthly_df, target_col, runtime_config):
                ...

            def forecast_step(self, values, model_result, runtime_config, monthly_df):
                ...

        registry.register(_TestModel)
        entry = registry.get("test_reg_model")
        assert entry.key == "test_reg_model"
        assert entry.label == "Test Reg Model"
        assert entry.model_cls is _TestModel

    def test_registry_get_unknown_raises_keyerror(self):
        registry = InsightRegistry()
        with pytest.raises(KeyError, match="Insight model not found"):
            registry.get("nonexistent_model")

    def test_registry_build_instance(self):
        registry = InsightRegistry()

        class _BuildModel(BaseInsightModel):
            model_key = "build_test"
            label = "Build Test"
            auto_register = True

            def backtest(self, monthly_df, target_col, runtime_config):
                ...

            def forecast_step(self, values, model_result, runtime_config, monthly_df):
                ...

        registry.register(_BuildModel)
        instance = registry.build("build_test")
        assert isinstance(instance, _BuildModel)

    def test_registry_name_map(self):
        registry = InsightRegistry()

        class _NameModel(BaseInsightModel):
            model_key = "name_test"
            label = "Name Test"
            auto_register = True

            def backtest(self, monthly_df, target_col, runtime_config):
                ...

            def forecast_step(self, values, model_result, runtime_config, monthly_df):
                ...

        registry.register(_NameModel)
        name_map = registry.get_name_map()
        assert name_map["name_test"] == "Name Test"

        label_map = registry.get_label_to_key_map()
        assert label_map["Name Test"] == "name_test"

    def test_registry_list_models_sorted(self):
        registry = InsightRegistry()
        models = registry.list_models()
        # 应按 (category, label) 排序
        keys = [(m.category, m.label) for m in models]
        assert keys == sorted(keys)

    def test_registry_get_schema(self):
        registry = InsightRegistry()

        class _SchemaModel(BaseInsightModel):
            model_key = "schema_reg"
            label = "Schema Reg"
            auto_register = True

            def backtest(self, monthly_df, target_col, runtime_config):
                ...

            def forecast_step(self, values, model_result, runtime_config, monthly_df):
                ...

        registry.register(_SchemaModel)
        schema = registry.get_schema("schema_reg")
        assert schema == {"groups": []}

    def test_registry_get_eligible_models_default(self):
        """is_eligible 默认返回 True，所有注册模型都应 eligible。"""
        registry = InsightRegistry()

        class _EligModel1(BaseInsightModel):
            model_key = "elig_1"
            label = "Elig 1"
            auto_register = True

            def backtest(self, monthly_df, target_col, runtime_config):
                ...

            def forecast_step(self, values, model_result, runtime_config, monthly_df):
                ...

        registry.register(_EligModel1)
        # 提供包含 target_col 的 DataFrame，避免其他已注册模型的 is_eligible 抛出 KeyError
        eligible = registry.get_eligible_models(pd.DataFrame({"col": [1.0] * 30}), "col", {})
        assert "elig_1" in eligible


class TestRegistryHelpers:
    """注册器辅助函数测试"""

    def test_build_available_models_includes_auto_and_recommended(self):
        """build_available_models 应包含 '自动优选' 和 '系统推荐'。"""
        models = build_available_models()
        values = [m["value"] for m in models]
        assert "auto" in values
        assert "recommended" in values

    def test_get_insight_name_map_returns_dict(self):
        """get_insight_name_map 应返回字典。"""
        name_map = get_insight_name_map()
        assert isinstance(name_map, dict)

    def test_global_registry_singleton(self):
        """insight_registry 应是 InsightRegistry 实例。"""
        assert isinstance(insight_registry, InsightRegistry)
