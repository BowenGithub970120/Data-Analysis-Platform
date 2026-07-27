"""market_insight application 层服务测试

使用 mock 替代真实数据库连接和复杂预测管线，
重点测试参数校验、模型推荐评分、迭代预测回退逻辑等。
"""

from __future__ import annotations

from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest

from backend.src.apps.market_insight.domain.constants import ModelResult
from backend.src.apps.market_insight.domain.models import (
    build_model_recommendations,
    get_last_failed_models,
    iterative_forecast,
)

# ── build_model_recommendations ──────────────────────────────────────────────


class TestBuildModelRecommendations:
    """build_model_recommendations 评分逻辑测试"""

    def test_empty_series_returns_empty(self):
        """目标列为空时应返回空列表。"""
        monthly_df = pd.DataFrame({"total_import": [np.nan, np.nan]})
        result = build_model_recommendations(monthly_df, {}, target_col="total_import")
        assert result == []

    def test_empty_candidates_returns_empty(self):
        """候选模型为空时应返回空列表。"""
        monthly_df = pd.DataFrame({"total_import": [100, 200, 300]})
        result = build_model_recommendations(monthly_df, {}, target_col="total_import")
        assert result == []

    def test_single_model_recommendation(self):
        """单个模型应返回一条推荐记录。"""
        monthly_df = pd.DataFrame({"total_import": list(range(100, 130))})
        model = ModelResult(
            model_name="autoregressive",
            forecast=130.0,
            backtest_mape=5.0,
            backtest_mae=3.0,
            backtest_rmse=4.0,
            predictions=pd.Series([100, 110, 120]),
            residuals=pd.Series([1, -1, 2]),
            diagnostics={"white_noise_pass": 1},
        )
        result = build_model_recommendations(monthly_df, {"autoregressive": model})
        assert len(result) == 1
        assert result[0]["value"] == "autoregressive"
        assert result[0]["priority"] > 0
        assert isinstance(result[0]["reason"], str)

    def test_multiple_models_sorted_by_priority(self):
        """多个模型应按 priority 降序排列。"""
        monthly_df = pd.DataFrame({"total_import": list(range(100, 130))})
        good_model = ModelResult(
            model_name="arima",
            forecast=130.0,
            backtest_mape=2.0,
            backtest_mae=1.0,
            backtest_rmse=1.5,
            predictions=pd.Series(dtype=float),
            residuals=pd.Series(dtype=float),
            diagnostics={"white_noise_pass": 1},
        )
        bad_model = ModelResult(
            model_name="sarima",
            forecast=130.0,
            backtest_mape=20.0,
            backtest_mae=15.0,
            backtest_rmse=18.0,
            predictions=pd.Series(dtype=float),
            residuals=pd.Series(dtype=float),
            diagnostics={},
        )
        result = build_model_recommendations(monthly_df, {"arima": good_model, "sarima": bad_model})
        assert len(result) == 2
        # MAPE 更低的模型得分应更高
        assert result[0]["priority"] >= result[1]["priority"]

    def test_nan_mape_model_still_included(self):
        """backtest_mape 为 NaN 的模型仍应被包含，但得分较低。"""
        monthly_df = pd.DataFrame({"total_import": list(range(100, 130))})
        failed_model = ModelResult(
            model_name="failed_model",
            forecast=0.0,
            backtest_mape=float(np.nan),
            backtest_mae=float(np.nan),
            backtest_rmse=float(np.nan),
            predictions=pd.Series(dtype=float),
            residuals=pd.Series(dtype=float),
            diagnostics={},
        )
        result = build_model_recommendations(monthly_df, {"failed_model": failed_model})
        assert len(result) == 1
        assert result[0]["value"] == "failed_model"

    def test_custom_target_col(self):
        """应支持自定义 target_col。"""
        monthly_df = pd.DataFrame({"custom_col": [100, 200, 300, 400, 500, 600, 700, 800]})
        model = ModelResult(
            model_name="x",
            forecast=900.0,
            backtest_mape=10.0,
            backtest_mae=5.0,
            backtest_rmse=7.0,
            predictions=pd.Series(dtype=float),
            residuals=pd.Series(dtype=float),
            diagnostics={},
        )
        result = build_model_recommendations(monthly_df, {"x": model}, target_col="custom_col")
        assert len(result) == 1


# ── get_last_failed_models ───────────────────────────────────────────────────


class TestGetLastFailedModels:
    """get_last_failed_models 状态查询测试"""

    def test_returns_list(self):
        """应返回列表类型。"""
        result = get_last_failed_models()
        assert isinstance(result, list)

    def test_returns_sorted_list(self):
        """应返回排序后的列表。"""
        # 直接操作模块级集合
        from backend.src.apps.market_insight.domain import models as models_module

        original = set(models_module._LAST_FAILED_MODELS)
        try:
            models_module._LAST_FAILED_MODELS = {"zebra", "apple", "mango"}
            result = get_last_failed_models()
            assert result == ["apple", "mango", "zebra"]
        finally:
            models_module._LAST_FAILED_MODELS = original

    def test_empty_set_returns_empty_list(self):
        """空集合应返回空列表。"""
        from backend.src.apps.market_insight.domain import models as models_module

        original = set(models_module._LAST_FAILED_MODELS)
        try:
            models_module._LAST_FAILED_MODELS = set()
            assert get_last_failed_models() == []
        finally:
            models_module._LAST_FAILED_MODELS = original


# ── iterative_forecast ───────────────────────────────────────────────────────


class TestIterativeForecast:
    """迭代预测测试"""

    def test_v1_fallback_repeats_last_value(self):
        """v1 回退路径：模型不在注册器中时，应重复最后一个值。"""
        monthly_df = pd.DataFrame({"total_import": [100.0, 200.0, 300.0]})
        model = ModelResult(
            model_name="nonexistent_model_xyz",
            forecast=300.0,
            backtest_mape=5.0,
            backtest_mae=3.0,
            backtest_rmse=4.0,
            predictions=pd.Series(dtype=float),
            residuals=pd.Series(dtype=float),
            diagnostics={},
        )
        runtime_config = {"iterative_forecast_v2": False, "target_col": "total_import"}
        outputs = iterative_forecast(monthly_df, model, horizon=3, runtime_config=runtime_config)
        assert len(outputs) == 3
        assert all(v == 300.0 for v in outputs)

    def test_v1_fallback_with_empty_runtime_config(self):
        """runtime_config 为空时 v2 默认 True，但传入 v2=False 应走 v1。"""
        monthly_df = pd.DataFrame({"total_import": [50.0, 60.0, 70.0, 80.0]})
        model = ModelResult(
            model_name="unknown_label",
            forecast=80.0,
            backtest_mape=5.0,
            backtest_mae=3.0,
            backtest_rmse=4.0,
            predictions=pd.Series(dtype=float),
            residuals=pd.Series(dtype=float),
            diagnostics={},
        )
        outputs = iterative_forecast(monthly_df, model, horizon=2, runtime_config={"iterative_forecast_v2": False})
        assert len(outputs) == 2
        # target_col 默认 "total_import"，最后值 80.0
        assert all(v == 80.0 for v in outputs)

    def test_v2_falls_back_to_v1_for_unknown_model(self):
        """v2 路径遇到未知模型名时应回退到 v1。"""
        monthly_df = pd.DataFrame({"total_import": [10.0, 20.0, 30.0]})
        model = ModelResult(
            model_name="definitely_not_registered",
            forecast=30.0,
            backtest_mape=5.0,
            backtest_mae=3.0,
            backtest_rmse=4.0,
            predictions=pd.Series(dtype=float),
            residuals=pd.Series(dtype=float),
            diagnostics={},
        )
        # v2=True (默认)，但模型名不在注册器中 → 回退 v1 → 重复最后值
        outputs = iterative_forecast(monthly_df, model, horizon=2, runtime_config={})
        assert len(outputs) == 2
        assert all(v == 30.0 for v in outputs)

    def test_horizon_zero_returns_empty(self):
        """horizon=0 应返回空列表。"""
        monthly_df = pd.DataFrame({"total_import": [10.0, 20.0]})
        model = ModelResult(
            model_name="x",
            forecast=20.0,
            backtest_mape=5.0,
            backtest_mae=3.0,
            backtest_rmse=4.0,
            predictions=pd.Series(dtype=float),
            residuals=pd.Series(dtype=float),
            diagnostics={},
        )
        outputs = iterative_forecast(monthly_df, model, horizon=0, runtime_config={"iterative_forecast_v2": False})
        assert outputs == []


# ── calculate_market_insight 参数校验 ────────────────────────────────────────


class TestCalculateMarketInsightValidation:
    """calculate_market_insight 入参校验测试

    通过 mock 配置读取函数，避免依赖真实配置文件和数据源。
    """

    @pytest.fixture(autouse=True)
    def _mock_config(self):
        """mock 掉配置读取，避免文件 I/O 和数据源依赖。"""
        with (
            patch(
                "backend.src.apps.market_insight.application.orchestrator.get_market_insight_source_config",
                return_value={"data_source_mode": "preset", "selected_feature_columns": []},
            ),
            patch(
                "backend.src.apps.market_insight.application.orchestrator.get_market_insight_runtime_config",
                return_value={"target_col": "total_import", "target_label": "总计"},
            ),
            patch(
                "backend.src.apps.market_insight.application.orchestrator.get_insight_name_map",
                return_value={},
            ),
        ):
            yield

    def test_horizon_too_low(self):
        """horizon < 1 应抛出 ValueError。"""
        from backend.src.apps.market_insight.application.orchestrator import calculate_market_insight

        with pytest.raises(ValueError, match="预测期数"):
            calculate_market_insight(horizon=0)

    def test_horizon_too_high(self):
        """horizon > 12 应抛出 ValueError。"""
        from backend.src.apps.market_insight.application.orchestrator import calculate_market_insight

        with pytest.raises(ValueError, match="预测期数"):
            calculate_market_insight(horizon=13)

    def test_history_window_too_low(self):
        """history_window < 6 应抛出 ValueError。"""
        from backend.src.apps.market_insight.application.orchestrator import calculate_market_insight

        with pytest.raises(ValueError, match="历史窗口"):
            calculate_market_insight(horizon=1, history_window=5)

    def test_history_window_too_high(self):
        """history_window > 60 应抛出 ValueError。"""
        from backend.src.apps.market_insight.application.orchestrator import calculate_market_insight

        with pytest.raises(ValueError, match="历史窗口"):
            calculate_market_insight(horizon=1, history_window=61)

    def test_invalid_model_mode(self):
        """model_mode 不在允许集合中时应抛出 ValueError。"""
        from backend.src.apps.market_insight.application.orchestrator import calculate_market_insight

        with pytest.raises(ValueError, match="不支持的模型模式"):
            calculate_market_insight(horizon=1, history_window=18, model_mode="totally_invalid_mode")

    def test_valid_model_mode_auto_passes_validation(self):
        """model_mode='auto' 应通过校验（后续因无数据或配置缺失而失败）。"""
        from backend.src.apps.market_insight.application.orchestrator import calculate_market_insight

        # auto 模式通过校验后，preset 模式会尝试读 SQLite 数据
        # 没有 SQLite 数据或配置缺失时可能抛 FileNotFoundError / ValueError / KeyError
        # 关键验证点：错误信息不包含 "不支持的模型模式"
        with pytest.raises(Exception) as exc_info:
            calculate_market_insight(horizon=1, history_window=18, model_mode="auto")
        assert "不支持的模型模式" not in str(exc_info.value)

    def test_valid_model_mode_recommended_passes_validation(self):
        """model_mode='recommended' 应通过校验。"""
        from backend.src.apps.market_insight.application.orchestrator import calculate_market_insight

        with pytest.raises(Exception) as exc_info:
            calculate_market_insight(horizon=1, history_window=18, model_mode="recommended")
        assert "不支持的模型模式" not in str(exc_info.value)


# ── _build_market_insight_result 样本不足校验 ────────────────────────────────


class TestBuildMarketInsightResultValidation:
    """_build_market_insight_result 样本不足校验测试"""

    def test_insufficient_samples_raises_value_error(self):
        """训练集中非空样本不足时应抛出 ValueError。"""
        from backend.src.apps.market_insight.application.orchestrator import _build_market_insight_result

        # 构造只有 2 个非空值的 DataFrame，远少于 dynamic_min_train_size
        monthly_df = pd.DataFrame(
            {
                "date": pd.date_range("2024-01-01", periods=6, freq="MS"),
                "total_import": [100.0, np.nan, np.nan, np.nan, np.nan, 200.0],
                "arrive_actual": [90.0, np.nan, np.nan, np.nan, np.nan, 180.0],
            }
        )

        with patch(
            "backend.src.apps.market_insight.application.orchestrator.get_market_insight_runtime_config",
            return_value={
                "target_col": "total_import",
                "target_label": "总计",
                "target_series_label": "总进口量",
                "min_train_size": 12,
                "seasonal_period": 12,
            },
        ):
            with pytest.raises(ValueError, match="样本不足"):
                _build_market_insight_result(
                    monthly_df=monthly_df,
                    used_columns=["total_import"],
                    unused_columns=[],
                    ranked_unused=pd.DataFrame(),
                    history_window=18,
                    horizon=1,
                    model_mode="auto",
                    target_month=None,
                    backcast_targets=None,
                    seasonal_period=12,
                    seasonal_model="additive",
                    source_config={},
                    quality={},
                )
