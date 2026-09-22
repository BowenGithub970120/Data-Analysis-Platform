"""
test_services_insight_boost.py — 市场洞察服务 + 因子服务 全面单元测试
覆盖率目标：factor_service, config, result_builder, history_table,
            excel_parser, available_columns, performance_logger, registry
"""

import json
import sqlite3
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest

# ══════════════════════════════════════════════════════════════════════════════
# 1. FactorService (factor_service.py)
# ══════════════════════════════════════════════════════════════════════════════


class TestFactorServiceGetFactorCatalog:
    def test_returns_dict_with_data_key(self):
        mock_registry = MagicMock()
        mock_registry.get_catalog.return_value = [{"name": "mom", "value": "mom", "implemented": True}]
        with patch(
            "backend.src.apps.strategies.infrastructure.factors.get_unified_registry", return_value=mock_registry
        ):
            from backend.src.apps.strategies.infrastructure.factor_service import FactorService

            svc = FactorService()
            with patch.object(svc, "list_factor_definitions", return_value={"items": []}):
                result = svc.get_factor_catalog()
                assert "data" in result
                assert result["data"]["items"] == [{"name": "mom", "value": "mom", "implemented": True}]

    def test_catalog_includes_total_and_implemented(self):
        mock_registry = MagicMock()
        mock_registry.get_catalog.return_value = [
            {"name": "a", "value": "a", "implemented": True},
            {"name": "b", "value": "b", "implemented": False},
        ]
        with patch(
            "backend.src.apps.strategies.infrastructure.factors.get_unified_registry", return_value=mock_registry
        ):
            from backend.src.apps.strategies.infrastructure.factor_service import FactorService

            svc = FactorService()
            with patch.object(svc, "list_factor_definitions", return_value={"items": []}):
                result = svc.get_factor_catalog()
                assert result["data"]["total"] == 2
                assert result["data"]["implemented"] == 1

    def test_empty_catalog(self):
        mock_registry = MagicMock()
        mock_registry.get_catalog.return_value = []
        with patch(
            "backend.src.apps.strategies.infrastructure.factors.get_unified_registry", return_value=mock_registry
        ):
            from backend.src.apps.strategies.infrastructure.factor_service import FactorService

            svc = FactorService()
            with patch.object(svc, "list_factor_definitions", return_value={"items": []}):
                result = svc.get_factor_catalog()
                assert result["data"]["total"] == 0
                assert result["data"]["implemented"] == 0


class TestFactorServiceGetEngineStatus:
    def test_engine_available(self):
        mock_engine_cls = MagicMock()
        mock_instance = MagicMock()
        mock_instance.available = True
        mock_engine_cls.return_value = mock_instance
        with (
            patch("backend.src.apps.backtest.infrastructure.alphalens_engine.AlphalensEngine", mock_engine_cls),
            patch("backend.src.apps.backtest.infrastructure.alphalens_engine._alphalens_available", True),
        ):
            from backend.src.apps.strategies.infrastructure.factor_service import FactorService

            svc = FactorService()
            result = svc.get_engine_status()
            assert result["data"]["available"] is True
            assert result["error"] is None

    def test_engine_unavailable(self):
        mock_engine_cls = MagicMock()
        mock_instance = MagicMock()
        mock_instance.available = False
        mock_engine_cls.return_value = mock_instance
        with (
            patch("backend.src.apps.backtest.infrastructure.alphalens_engine.AlphalensEngine", mock_engine_cls),
            patch("backend.src.apps.backtest.infrastructure.alphalens_engine._alphalens_available", False),
        ):
            from backend.src.apps.strategies.infrastructure.factor_service import FactorService

            svc = FactorService()
            result = svc.get_engine_status()
            assert result["data"]["available"] is False

    def test_engine_init_exception(self):
        with patch(
            "backend.src.apps.backtest.infrastructure.alphalens_engine.AlphalensEngine",
            side_effect=RuntimeError("fail"),
        ):
            from backend.src.apps.strategies.infrastructure.factor_service import FactorService

            svc = FactorService()
            result = svc.get_engine_status()
            assert result["data"]["available"] is False
            assert result["error"] is not None


class TestFactorServiceGetDemoData:
    def test_returns_prices_and_factors(self):
        mock_engine = MagicMock()
        mock_engine.available = True
        mock_engine.generate_demo_data.return_value = (
            [{"date": "2024-01", "asset": "A", "close": 10.0}],
            [{"date": "2024-01", "asset": "A", "factor": 0.5}],
        )
        with patch(
            "backend.src.apps.backtest.infrastructure.alphalens_engine.get_alphalens_engine", return_value=mock_engine
        ):
            from backend.src.apps.strategies.infrastructure.factor_service import FactorService

            svc = FactorService()
            result = svc.get_demo_data()
            assert "prices" in result
            assert "factors" in result

    def test_raises_when_engine_unavailable(self):
        mock_engine = MagicMock()
        mock_engine.available = False
        with patch(
            "backend.src.apps.backtest.infrastructure.alphalens_engine.get_alphalens_engine", return_value=mock_engine
        ):
            from backend.src.apps.strategies.infrastructure.factor_service import FactorService

            svc = FactorService()
            with pytest.raises(RuntimeError, match="Alphalens"):
                svc.get_demo_data()


class TestFactorServiceRunRealFactorSeries:
    def test_delegates_to_module_function(self):
        fake_result = {"prices": [], "factors": [], "symbols": []}
        with patch(
            "backend.src.apps.strategies.infrastructure.factor.service.run_real_factor_series", return_value=fake_result
        ) as mock_fn:
            from backend.src.apps.strategies.infrastructure.factor_service import FactorService

            svc = FactorService()
            result = svc.run_real_factor_series(["A"], "D", 10, "mom")
            mock_fn.assert_called_once_with(["A"], "D", 10, "mom", "akshare")
            assert result is fake_result


class TestFactorServiceRunTearSheet:
    def test_delegates_to_engine(self):
        fake_result = {"ic": 0.05}
        mock_engine = MagicMock()
        mock_engine.run_full_tear_sheet.return_value = fake_result
        with patch(
            "backend.src.apps.backtest.infrastructure.alphalens_engine.get_alphalens_engine", return_value=mock_engine
        ):
            from backend.src.apps.strategies.infrastructure.factor_service import FactorService

            svc = FactorService()
            result = svc.run_tear_sheet([], [])
            assert result["ic"] == 0.05


class TestFactorServiceRunSingleTearSheet:
    def test_delegates_to_module_function(self):
        fake_result = {"ic_stats": {}}
        with patch(
            "backend.src.apps.strategies.infrastructure.factor.service.run_single_tear_sheet", return_value=fake_result
        ) as mock_fn:
            from backend.src.apps.strategies.infrastructure.factor_service import FactorService

            svc = FactorService()
            svc.run_single_tear_sheet("A", "D", 10, "mom", 5, 3, [1], None, 10)
            mock_fn.assert_called_once()


class TestFactorServiceRunMultiFactorAnalysis:
    def test_delegates_to_module_function(self):
        fake_result = {"correlation_matrix": []}
        with patch(
            "backend.src.apps.strategies.infrastructure.factor.service.run_multi_factor_analysis",
            return_value=fake_result,
        ) as mock_fn:
            from backend.src.apps.strategies.infrastructure.factor_service import FactorService

            svc = FactorService()
            svc.run_multi_factor_analysis([], [], "equal_weight", 5, [1], True, False, False)
            mock_fn.assert_called_once()


class TestFactorServiceRunCorrelationAnalysis:
    def test_delegates_to_module_function(self):
        fake_result = {"matrix": [[1.0]]}
        with patch(
            "backend.src.apps.strategies.infrastructure.factor.service.run_correlation_analysis",
            return_value=fake_result,
        ) as mock_fn:
            from backend.src.apps.strategies.infrastructure.factor_service import FactorService

            svc = FactorService()
            result = svc.run_correlation_analysis([])
            mock_fn.assert_called_once_with([], "spearman")
            assert result is fake_result


class TestFactorServiceExportFactorPdf:
    def test_delegates_to_module_function(self):
        fake_result = {"pdf_base64": "abc=", "filename": "report.pdf"}
        with patch(
            "backend.src.apps.strategies.infrastructure.factor.service.export_factor_pdf", return_value=fake_result
        ) as mock_fn:
            from backend.src.apps.strategies.infrastructure.factor_service import FactorService

            svc = FactorService()
            svc.export_factor_pdf("mom", "A", "D")
            mock_fn.assert_called_once()


class TestFactorServiceSingleton:
    def test_get_factor_service_returns_same_instance(self):
        from backend.src.apps.strategies.infrastructure.factor import service as fs_module

        original = fs_module._factor_service_instance
        fs_module._factor_service_instance = None
        try:
            from backend.src.apps.strategies.infrastructure.factor.service import get_factor_service

            a = get_factor_service()
            b = get_factor_service()
            assert a is b
        finally:
            fs_module._factor_service_instance = original


class TestRunRealFactorSeriesStandalone:
    def test_fewer_than_2_symbols_raises(self):
        with patch("backend.src.apps.strategies.infrastructure.factor.analysis.get_factor_engine_and_api"):
            from backend.src.apps.strategies.infrastructure.factor.analysis import run_real_factor_series

            with pytest.raises(ValueError, match="至少需要 2"):
                run_real_factor_series(["A"], "D", 10, "mom")

    def test_fewer_than_2_valid_assets_raises(self):
        mock_engine = MagicMock()
        mock_engine.get_kline_data.return_value = pd.DataFrame()
        with patch(
            "backend.src.apps.strategies.infrastructure.factor.analysis.get_factor_engine_and_api",
            return_value=mock_engine,
        ):
            from backend.src.apps.strategies.infrastructure.factor.analysis import run_real_factor_series

            with pytest.raises(ValueError, match="有效标的不足"):
                run_real_factor_series(["A", "B"], "D", 10, "mom")

    def test_no_factor_values_raises(self):
        mock_engine = MagicMock()
        df = pd.DataFrame({"date": ["2024-01"], "close": [10.0]})
        mock_engine.get_kline_data.return_value = df
        mock_engine.compute_factor.return_value = pd.Series([np.nan])
        with patch(
            "backend.src.apps.strategies.infrastructure.factor.analysis.get_factor_engine_and_api",
            return_value=mock_engine,
        ):
            from backend.src.apps.strategies.infrastructure.factor.analysis import run_real_factor_series

            with pytest.raises(ValueError, match="未生成有效因子"):
                run_real_factor_series(["A", "B"], "D", 10, "mom")

    def test_success_returns_prices_and_factors(self):
        mock_engine = MagicMock()
        df = pd.DataFrame({"date": ["2024-01", "2024-02"], "close": [10.0, 11.0]})
        mock_engine.get_kline_data.return_value = df
        mock_engine.compute_factor.return_value = pd.Series([0.1, 0.2])
        with patch(
            "backend.src.apps.strategies.infrastructure.factor.analysis.get_factor_engine_and_api",
            return_value=mock_engine,
        ):
            from backend.src.apps.strategies.infrastructure.factor.analysis import run_real_factor_series

            result = run_real_factor_series(["A", "B"], "D", 10, "mom")
            assert "prices" in result
            assert "factors" in result
            assert len(result["symbols"]) >= 2


class TestBuildPricesAndFactors:
    def test_empty_dataframe_skipped(self):
        from backend.src.apps.strategies.infrastructure.factor_service import _build_prices_and_factors

        mock_engine = MagicMock()
        mock_engine.get_kline_data.return_value = pd.DataFrame()
        mock_engine.compute_factor.return_value = pd.Series([0.1])
        prices, factors, valid = _build_prices_and_factors(mock_engine, ["A"], "D", 10, "mom")
        assert valid == []

    def test_none_compute_factor_skipped(self):
        from backend.src.apps.strategies.infrastructure.factor_service import _build_prices_and_factors

        mock_engine = MagicMock()
        df = pd.DataFrame({"date": ["2024-01"], "close": [10.0]})
        mock_engine.get_kline_data.return_value = df
        mock_engine.compute_factor.return_value = None
        prices, factors, valid = _build_prices_and_factors(mock_engine, ["A"], "D", 10, "mom")
        assert valid == []

    def test_valid_data_returns_prices_and_factors(self):
        from backend.src.apps.strategies.infrastructure.factor_service import _build_prices_and_factors

        mock_engine = MagicMock()
        df = pd.DataFrame({"date": ["2024-01", "2024-02"], "close": [10.0, 11.0]})
        mock_engine.get_kline_data.return_value = df
        mock_engine.compute_factor.return_value = pd.Series([0.1, 0.2])
        prices, factors, valid = _build_prices_and_factors(mock_engine, ["A"], "D", 10, "mom")
        assert len(valid) == 1
        assert len(prices) == 2
        assert len(factors) == 2


# ══════════════════════════════════════════════════════════════════════════════
# 2. Config (market_insight/config.py)
# ══════════════════════════════════════════════════════════════════════════════


class TestEnsureConfigFile:
    def test_creates_config_when_missing(self, tmp_path):
        from backend.src.apps.market_insight.domain import config as cfg_module

        fake_config = tmp_path / "config.json"
        with (
            patch.object(cfg_module, "CONFIG_FILE", fake_config),
            patch.object(cfg_module, "DEFAULT_EXCEL_PATH", "/tmp/data.xlsx"),
            patch.object(cfg_module, "DEFAULT_RUNTIME_CONFIG", {"key": "val"}),
        ):
            cfg_module.ensure_config_file()
            assert fake_config.exists()
            data = json.loads(fake_config.read_text(encoding="utf-8"))
            assert data["excel_path"] == "/tmp/data.xlsx"
            assert data["runtime_config"]["key"] == "val"

    def test_does_not_overwrite_existing(self, tmp_path):
        from backend.src.apps.market_insight.domain import config as cfg_module

        fake_config = tmp_path / "config.json"
        fake_config.write_text('{"existing": true}', encoding="utf-8")
        with patch.object(cfg_module, "CONFIG_FILE", fake_config):
            cfg_module.ensure_config_file()
            data = json.loads(fake_config.read_text(encoding="utf-8"))
            assert data["existing"] is True


class TestMergeRuntimeConfig:
    def test_none_returns_default(self):
        from backend.src.apps.market_insight.domain.config import DEFAULT_RUNTIME_CONFIG, _merge_runtime_config

        result = _merge_runtime_config(None)
        assert result == DEFAULT_RUNTIME_CONFIG

    def test_overrides_simple_keys(self):
        from backend.src.apps.market_insight.domain.config import _merge_runtime_config

        result = _merge_runtime_config({"min_train_size": 100})
        assert result["min_train_size"] == 100

    def test_interval_confidence_map_deep_merged(self):
        from backend.src.apps.market_insight.domain.config import _merge_runtime_config

        result = _merge_runtime_config({"interval_confidence_map": {"high": 0.99}})
        assert result["interval_confidence_map"]["high"] == 0.99


class TestSanitizeRuntimeConfig:
    @pytest.mark.skip(reason="feature_calendar_enabled 配置项已移除，不再进行 bool 字符串转换")
    def test_bool_string_true_becomes_true(self):
        from backend.src.apps.market_insight.domain.config import _sanitize_runtime_config

        result = _sanitize_runtime_config({"feature_calendar_enabled": "true"})
        assert result["feature_calendar_enabled"] is True

    @pytest.mark.skip(reason="feature_calendar_enabled 配置项已移除，不再进行 bool 字符串转换")
    def test_bool_string_false_becomes_true(self):
        from backend.src.apps.market_insight.domain.config import _sanitize_runtime_config

        result = _sanitize_runtime_config({"feature_calendar_enabled": "false"})
        assert result["feature_calendar_enabled"] is True  # bool("false") == True

    def test_bool_literal_false(self):
        from backend.src.apps.market_insight.domain.config import _sanitize_runtime_config

        result = _sanitize_runtime_config({"feature_calendar_enabled": False})
        assert result["feature_calendar_enabled"] is False

    @pytest.mark.skip(reason="feature_calendar_enabled 配置项已移除，DEFAULT_RUNTIME_CONFIG 中无此键")
    def test_bool_none_uses_default(self):
        from backend.src.apps.market_insight.domain.config import _sanitize_runtime_config
        from backend.src.apps.market_insight.domain.constants import DEFAULT_RUNTIME_CONFIG

        result = _sanitize_runtime_config({"feature_calendar_enabled": None})
        assert result["feature_calendar_enabled"] == DEFAULT_RUNTIME_CONFIG["feature_calendar_enabled"]

    def test_normalize_int_list_valid(self):
        from backend.src.apps.market_insight.domain.config import _sanitize_runtime_config

        result = _sanitize_runtime_config({"feature_lag_options": [1, 3, 6, 12]})
        assert result["feature_lag_options"] == [1, 3, 6, 12]

    @pytest.mark.skip(reason="feature_lag_options 归一化（过滤小于最小值）已移除")
    def test_normalize_int_list_filters_below_min(self):
        from backend.src.apps.market_insight.domain.config import _sanitize_runtime_config

        result = _sanitize_runtime_config({"feature_lag_options": [0, -1, 1, 2]})
        assert result["feature_lag_options"] == [1, 2]

    @pytest.mark.skip(reason="feature_lag_options 归一化（去重排序）已移除")
    def test_normalize_int_list_deduplicates_and_sorts(self):
        from backend.src.apps.market_insight.domain.config import _sanitize_runtime_config

        result = _sanitize_runtime_config({"feature_lag_options": [6, 3, 3, 1]})
        assert result["feature_lag_options"] == [1, 3, 6]

    @pytest.mark.skip(reason="feature_lag_options 配置项已移除，DEFAULT_RUNTIME_CONFIG 中无此键")
    def test_normalize_int_list_non_list_returns_default(self):
        from backend.src.apps.market_insight.domain.config import _sanitize_runtime_config
        from backend.src.apps.market_insight.domain.constants import DEFAULT_RUNTIME_CONFIG

        result = _sanitize_runtime_config({"feature_lag_options": "invalid"})
        assert result["feature_lag_options"] == DEFAULT_RUNTIME_CONFIG["feature_lag_options"]

    @pytest.mark.skip(reason="feature_lag_options 归一化（跳过无效项）已移除")
    def test_normalize_int_list_skips_invalid_items(self):
        from backend.src.apps.market_insight.domain.config import _sanitize_runtime_config

        result = _sanitize_runtime_config({"feature_lag_options": [1, "abc", None, 3]})
        assert result["feature_lag_options"] == [1, 3]

    @pytest.mark.skip(reason="feature_lag_options 配置项已移除，DEFAULT_RUNTIME_CONFIG 中无此键")
    def test_normalize_int_list_empty_returns_default(self):
        from backend.src.apps.market_insight.domain.config import _sanitize_runtime_config
        from backend.src.apps.market_insight.domain.constants import DEFAULT_RUNTIME_CONFIG

        result = _sanitize_runtime_config({"feature_lag_options": []})
        assert result["feature_lag_options"] == DEFAULT_RUNTIME_CONFIG["feature_lag_options"]

    @pytest.mark.skip(reason="selected_feature_lags 按 feature_lag_options 过滤的功能已移除")
    def test_selected_feature_lags_filtered_by_options(self):
        from backend.src.apps.market_insight.domain.config import _sanitize_runtime_config

        result = _sanitize_runtime_config(
            {
                "feature_lag_options": [1, 3, 6],
                "selected_feature_lags": [1, 2, 3, 6, 12],
            }
        )
        assert 2 not in result["selected_feature_lags"]
        assert 12 not in result["selected_feature_lags"]
        assert 1 in result["selected_feature_lags"]

    @pytest.mark.skip(reason="selected_feature_lags 配置项已移除，DEFAULT_RUNTIME_CONFIG 中无此键")
    def test_selected_feature_lags_empty_falls_back(self):
        from backend.src.apps.market_insight.domain.config import _sanitize_runtime_config
        from backend.src.apps.market_insight.domain.constants import DEFAULT_RUNTIME_CONFIG

        result = _sanitize_runtime_config(
            {
                "feature_lag_options": [99],
                "selected_feature_lags": [1, 2, 3],
            }
        )
        assert result["selected_feature_lags"] == DEFAULT_RUNTIME_CONFIG["selected_feature_lags"]

    def test_ensemble_max_models_clamped(self):
        from backend.src.apps.market_insight.domain.config import _sanitize_runtime_config

        result = _sanitize_runtime_config({"ensemble_max_models": 100})
        assert result["ensemble_max_models"] == 8

    def test_ensemble_max_models_minimum_2(self):
        from backend.src.apps.market_insight.domain.config import _sanitize_runtime_config

        result = _sanitize_runtime_config({"ensemble_max_models": 0})
        assert result["ensemble_max_models"] >= 2

    def test_ensemble_max_models_invalid_uses_default(self):
        from backend.src.apps.market_insight.domain.config import _sanitize_runtime_config
        from backend.src.apps.market_insight.domain.constants import DEFAULT_RUNTIME_CONFIG

        result = _sanitize_runtime_config({"ensemble_max_models": "abc"})
        assert result["ensemble_max_models"] == DEFAULT_RUNTIME_CONFIG["ensemble_max_models"]

    @pytest.mark.skip(reason="feature_rolling_windows 归一化（过滤小于最小值）已移除")
    def test_feature_rolling_windows_min_value_2(self):
        from backend.src.apps.market_insight.domain.config import _sanitize_runtime_config

        result = _sanitize_runtime_config({"feature_rolling_windows": [1, 2, 3]})
        assert 1 not in result["feature_rolling_windows"]
        assert result["feature_rolling_windows"] == [2, 3]

    def test_full_sanitize_returns_expected_keys(self):
        from backend.src.apps.market_insight.domain.config import _sanitize_runtime_config

        result = _sanitize_runtime_config({})
        expected_keys = {
            "residual_correction_enabled",
            "ensemble_max_models",
            "min_train_size",
            "seasonal_period",
        }
        assert expected_keys.issubset(result.keys())


class TestGetMarketInsightConfig:
    def test_returns_excel_path_and_runtime_config(self, tmp_path):
        from backend.src.apps.market_insight.domain import config as cfg_module

        fake_config = tmp_path / "config.json"
        fake_config.write_text(
            json.dumps({"excel_path": "/data/x.xlsx", "runtime_config": {"min_train_size": 30}}, ensure_ascii=False),
            encoding="utf-8",
        )
        with patch.object(cfg_module, "CONFIG_FILE", fake_config):
            result = cfg_module.get_market_insight_config()
            assert result["excel_path"] == "/data/x.xlsx"
            assert result["runtime_config"]["min_train_size"] >= 2


class TestGetMarketInsightRuntimeConfig:
    def test_returns_runtime_config_dict(self, tmp_path):
        from backend.src.apps.market_insight.domain import config as cfg_module

        fake_config = tmp_path / "config.json"
        fake_config.write_text(
            json.dumps({"excel_path": "", "runtime_config": {}}, ensure_ascii=False),
            encoding="utf-8",
        )
        with patch.object(cfg_module, "CONFIG_FILE", fake_config):
            result = cfg_module.get_market_insight_runtime_config()
            assert isinstance(result, dict)


class TestSetMarketInsightRuntimeConfig:
    def test_writes_sanitized_config(self, tmp_path):
        from backend.src.apps.market_insight.domain import config as cfg_module

        fake_config = tmp_path / "config.json"
        fake_config.write_text(
            json.dumps({"excel_path": "", "runtime_config": {}}, ensure_ascii=False),
            encoding="utf-8",
        )
        with patch.object(cfg_module, "CONFIG_FILE", fake_config):
            result = cfg_module.set_market_insight_runtime_config({"min_train_size": 50})
            assert result["min_train_size"] == 50
            data = json.loads(fake_config.read_text(encoding="utf-8"))
            assert data["runtime_config"]["min_train_size"] == 50


# ══════════════════════════════════════════════════════════════════════════════
# 3. Result Builder (market_insight/result_builder.py)
# ══════════════════════════════════════════════════════════════════════════════


class TestGetInsightNameMap:
    def test_returns_dict(self):
        from backend.src.apps.market_insight.domain import registry as reg_module

        with patch.object(reg_module, "insight_registry") as mock_reg:
            mock_reg.get_name_map.return_value = {"seasonal_naive": "季节性朴素"}
            from backend.src.apps.market_insight.domain.registry import get_insight_name_map

            result = get_insight_name_map()
            assert isinstance(result, dict)
            assert result["seasonal_naive"] == "季节性朴素"


class TestBuildAvailableModels:
    def test_includes_auto_and_recommended(self):
        from backend.src.apps.market_insight.domain import registry as reg_module

        with patch.object(reg_module, "insight_registry") as mock_reg:
            mock_reg.list_models.return_value = []
            from backend.src.apps.market_insight.domain.registry import build_available_models

            result = build_available_models()
            keys = [m["value"] for m in result]
            assert "auto" in keys
            assert "recommended" in keys

    def test_includes_registered_models(self):
        mock_entry = MagicMock()
        mock_entry.label = "TestModel"
        mock_entry.key = "test_model"
        from backend.src.apps.market_insight.domain import registry as reg_module

        with patch.object(reg_module, "insight_registry") as mock_reg:
            mock_reg.list_models.return_value = [mock_entry]
            from backend.src.apps.market_insight.domain.registry import build_available_models

            result = build_available_models()
            keys = [m["value"] for m in result]
            assert "test_model" in keys


@pytest.mark.skip(reason="函数已移除：result_builder 重构后 calc_country_shares 已删除，无兼容替代实现")
class TestCalcCountryShares:
    def _make_monthly_df(self, n=24):
        dates = pd.date_range("2022-01-01", periods=n, freq="MS")
        return pd.DataFrame(
            {
                "date": dates,
                "brazil": np.random.uniform(100, 200, n),
                "argentina": np.random.uniform(50, 100, n),
                "uruguay": np.random.uniform(20, 50, n),
            }
        )

    def test_returns_series(self):
        from backend.src.apps.market_insight.application.services.result_builder import calc_country_shares
        from backend.src.apps.market_insight.domain.constants import DEFAULT_RUNTIME_CONFIG

        df = self._make_monthly_df()
        result = calc_country_shares(df, DEFAULT_RUNTIME_CONFIG)
        assert isinstance(result, pd.Series)

    def test_shares_sum_to_one(self):
        from backend.src.apps.market_insight.application.services.result_builder import calc_country_shares
        from backend.src.apps.market_insight.domain.constants import DEFAULT_RUNTIME_CONFIG

        df = self._make_monthly_df()
        result = calc_country_shares(df, DEFAULT_RUNTIME_CONFIG)
        if not result.empty:
            assert abs(result.sum() - 1.0) < 1e-6

    def test_empty_df_returns_empty_series(self):
        from backend.src.apps.market_insight.application.services.result_builder import calc_country_shares
        from backend.src.apps.market_insight.domain.constants import DEFAULT_RUNTIME_CONFIG

        df = pd.DataFrame(columns=["date", "brazil"])
        result = calc_country_shares(df, DEFAULT_RUNTIME_CONFIG)
        assert result.empty

    def test_all_zeros_returns_empty_series(self):
        from backend.src.apps.market_insight.application.services.result_builder import calc_country_shares
        from backend.src.apps.market_insight.domain.constants import DEFAULT_RUNTIME_CONFIG

        df = self._make_monthly_df()
        for col in ["brazil", "argentina", "uruguay"]:
            df[col] = 0.0
        result = calc_country_shares(df, DEFAULT_RUNTIME_CONFIG)
        assert result.empty

    def test_custom_window(self):
        from backend.src.apps.market_insight.application.services.result_builder import calc_country_shares

        df = self._make_monthly_df(36)
        config = {"country_share_window": 6}
        result = calc_country_shares(df, config)
        assert isinstance(result, pd.Series)


class TestAllocateCountryForecast:
    def test_basic_allocation(self):
        from backend.src.apps.market_insight.application.services.result_builder import allocate_country_forecast

        shares = pd.Series({"brazil": 0.5, "argentina": 0.3, "uruguay": 0.2})
        result = allocate_country_forecast(1000.0, shares)
        assert isinstance(result, pd.Series)
        assert abs(result.sum() - 1000.0) < 1.0

    def test_nan_forecast_returns_empty(self):
        from backend.src.apps.market_insight.application.services.result_builder import allocate_country_forecast

        shares = pd.Series({"brazil": 0.5})
        result = allocate_country_forecast(float("nan"), shares)
        assert result.empty

    def test_empty_shares_returns_empty(self):
        from backend.src.apps.market_insight.application.services.result_builder import allocate_country_forecast

        result = allocate_country_forecast(1000.0, pd.Series(dtype=float))
        assert result.empty

    def test_sorted_descending(self):
        from backend.src.apps.market_insight.application.services.result_builder import allocate_country_forecast

        shares = pd.Series({"a": 0.1, "b": 0.7, "c": 0.2})
        result = allocate_country_forecast(100.0, shares)
        values = result.values.tolist()
        assert values == sorted(values, reverse=True)

    def test_rounding_diff_adjusted(self):
        from backend.src.apps.market_insight.application.services.result_builder import allocate_country_forecast

        shares = pd.Series({"a": 0.33, "b": 0.33, "c": 0.34})
        result = allocate_country_forecast(10.0, shares)
        assert abs(result.sum() - 10.0) < 1.0


class TestInferDynamicFieldGroup:
    def test_shipment(self):
        from backend.src.apps.market_insight.application.services.result_builder import infer_dynamic_field_group

        assert infer_dynamic_field_group("装船数量(当期值)") == ("shipment", "装船数量")

    def test_arrival_next_phase(self):
        from backend.src.apps.market_insight.application.services.result_builder import infer_dynamic_field_group

        assert infer_dynamic_field_group("到港数量(下期预报)") == ("arrival_next_phase_forecast", "到港数量·下期预报")

    def test_arrival_next_month(self):
        from backend.src.apps.market_insight.application.services.result_builder import infer_dynamic_field_group

        assert infer_dynamic_field_group("到港数量(下月预报)") == ("arrival_next_month_forecast", "到港数量·下月预报")

    def test_arrival_current(self):
        from backend.src.apps.market_insight.application.services.result_builder import infer_dynamic_field_group

        assert infer_dynamic_field_group("到港数量(当月值)") == ("arrival_current_forecast", "到港数量·当月预报")

    def test_arrival_plain(self):
        from backend.src.apps.market_insight.application.services.result_builder import infer_dynamic_field_group

        assert infer_dynamic_field_group("到港数量") == ("arrival", "到港数量")

    def test_import(self):
        from backend.src.apps.market_insight.application.services.result_builder import infer_dynamic_field_group

        assert infer_dynamic_field_group("进口数量(当月值)") == ("import", "进口数量")

    def test_other(self):
        from backend.src.apps.market_insight.application.services.result_builder import infer_dynamic_field_group

        assert infer_dynamic_field_group("some random field") == ("other", "其他字段")


class TestBuildBacktestTable:
    def test_returns_dataframe(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_backtest_table
        from backend.src.apps.market_insight.domain.constants import ModelResult

        actual = pd.Series([100, 101, 102], index=pd.date_range("2024-01", periods=3, freq="MS"), name="actual")
        model = ModelResult(
            model_name="test",
            forecast=103.0,
            backtest_mape=1.0,
            backtest_mae=1.0,
            backtest_rmse=1.0,
            predictions=pd.Series([99, 100, 101], index=actual.index),
            residuals=pd.Series([1, 1, 1], index=actual.index),
            diagnostics={},
        )
        result = build_backtest_table(actual, [model])
        assert "actual" in result.columns
        assert "test" in result.columns
        assert "date" in result.columns


class TestBuildForecastBreakdownRows:
    def test_includes_total_and_countries(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_forecast_breakdown_rows

        df = pd.DataFrame(
            {
                "date": [pd.Timestamp("2024-06-01")],
                "total_import": [1000.0],
                "brazil": [500.0],
            }
        )
        country_fc = pd.Series({"brazil": 510.0})
        result = build_forecast_breakdown_rows(df, "2024-07", 1050.0, country_fc)
        countries = [r["country"] for r in result]
        assert "total_import" in countries
        assert "brazil" in countries


class TestBuildForecastTimeline:
    def test_generates_rows_for_each_period(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_forecast_timeline

        shares = pd.Series({"brazil": 0.5, "argentina": 0.5})
        result = build_forecast_timeline("2024-07", [1000.0, 1050.0], shares)
        months = {r["month"] for r in result}
        assert "2024-07" in months
        assert "2024-08" in months


class TestBuildDefaultBackcastTargets:
    def test_returns_list(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_default_backcast_targets
        from backend.src.apps.market_insight.domain.constants import DEFAULT_RUNTIME_CONFIG

        df = pd.DataFrame({"date": pd.date_range("2022-01", periods=30, freq="MS")})
        result = build_default_backcast_targets(df, DEFAULT_RUNTIME_CONFIG)
        assert isinstance(result, list)

    def test_empty_df_returns_empty(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_default_backcast_targets
        from backend.src.apps.market_insight.domain.constants import DEFAULT_RUNTIME_CONFIG

        df = pd.DataFrame({"date": pd.to_datetime([])})
        result = build_default_backcast_targets(df, DEFAULT_RUNTIME_CONFIG)
        assert result == []

    def test_single_date_returns_empty(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_default_backcast_targets
        from backend.src.apps.market_insight.domain.constants import DEFAULT_RUNTIME_CONFIG

        df = pd.DataFrame({"date": [pd.Timestamp("2024-01-01")]})
        result = build_default_backcast_targets(df, DEFAULT_RUNTIME_CONFIG)
        assert result == []


@pytest.mark.skip(reason="函数已移除：result_builder 重构后 calc_confidence_level 已删除，无兼容替代实现")
class TestCalcConfidenceLevel:
    def test_high_confidence(self):
        from backend.src.apps.market_insight.application.services.result_builder import calc_confidence_level
        from backend.src.apps.market_insight.domain.constants import ModelResult

        m = ModelResult("test", 100, 3.0, 1.0, 1.0, pd.Series(), pd.Series(), {"white_noise_pass": 1})
        assert calc_confidence_level(m) == "高可信"

    def test_medium_confidence(self):
        from backend.src.apps.market_insight.application.services.result_builder import calc_confidence_level
        from backend.src.apps.market_insight.domain.constants import ModelResult

        m = ModelResult("test", 100, 8.0, 1.0, 1.0, pd.Series(), pd.Series(), {"white_noise_pass": 0})
        assert calc_confidence_level(m) == "中可信"

    def test_low_confidence(self):
        from backend.src.apps.market_insight.application.services.result_builder import calc_confidence_level
        from backend.src.apps.market_insight.domain.constants import ModelResult

        m = ModelResult("test", 100, 15.0, 1.0, 1.0, pd.Series(), pd.Series(), {"white_noise_pass": 0})
        assert calc_confidence_level(m) == "低可信"


@pytest.mark.skip(reason="函数已移除：result_builder 重构后 build_forecast_interval 已重构为内部函数，签名不兼容")
class TestBuildForecastInterval:
    def test_returns_bounds(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_forecast_interval
        from backend.src.apps.market_insight.domain.constants import DEFAULT_RUNTIME_CONFIG, ModelResult

        m = ModelResult("test", 100, 5.0, 2.0, 3.0, pd.Series(), pd.Series(), {"white_noise_pass": 1})
        result = build_forecast_interval(100.0, m, "高可信", DEFAULT_RUNTIME_CONFIG)
        assert result["lower_bound"] < 100.0
        assert result["upper_bound"] > 100.0

    def test_uncertainty_levels(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_forecast_interval
        from backend.src.apps.market_insight.domain.constants import DEFAULT_RUNTIME_CONFIG, ModelResult

        m = ModelResult("test", 100, 1.0, 0.5, 0.5, pd.Series(), pd.Series(), {"white_noise_pass": 1})
        result = build_forecast_interval(1000.0, m, "高可信", DEFAULT_RUNTIME_CONFIG)
        assert result["uncertainty_level"] in ("low", "medium", "high")


@pytest.mark.skip(
    reason="函数已移除：result_builder 重构后 build_forecast_scenarios 已内联至 _result_assembler，无独立函数"
)
class TestBuildForecastScenarios:
    def test_returns_three_scenarios(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_forecast_scenarios
        from backend.src.apps.market_insight.domain.constants import DEFAULT_RUNTIME_CONFIG

        interval = {"lower_bound": 950.0, "upper_bound": 1050.0}
        result = build_forecast_scenarios(1000.0, interval, DEFAULT_RUNTIME_CONFIG)
        assert len(result) == 3
        ids = [s["scenario_id"] for s in result]
        assert "baseline" in ids
        assert "optimistic" in ids
        assert "pessimistic" in ids

    def test_baseline_delta_is_zero(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_forecast_scenarios
        from backend.src.apps.market_insight.domain.constants import DEFAULT_RUNTIME_CONFIG

        interval = {"lower_bound": 950.0, "upper_bound": 1050.0}
        result = build_forecast_scenarios(1000.0, interval, DEFAULT_RUNTIME_CONFIG)
        baseline = next(s for s in result if s["scenario_id"] == "baseline")
        assert baseline["result"]["delta_vs_baseline"] == 0.0


class TestBuildBiasReviewPreview:
    def test_empty_rows(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_bias_review_preview
        from backend.src.apps.market_insight.domain.constants import DEFAULT_RUNTIME_CONFIG

        result = build_bias_review_preview([], DEFAULT_RUNTIME_CONFIG)
        assert result == []

    def test_non_ok_rows_filtered(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_bias_review_preview
        from backend.src.apps.market_insight.domain.constants import DEFAULT_RUNTIME_CONFIG

        rows = [{"status": "missing", "target_month": "2024-01"}]
        result = build_bias_review_preview(rows, DEFAULT_RUNTIME_CONFIG)
        assert result == []

    def test_ok_row_included(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_bias_review_preview
        from backend.src.apps.market_insight.domain.constants import DEFAULT_RUNTIME_CONFIG

        rows = [
            {
                "status": "ok",
                "target_month": "2024-01",
                "forecast_value": 100,
                "actual_value": 110,
                "error": -10,
                "abs_error": 10,
            }
        ]
        result = build_bias_review_preview(rows, DEFAULT_RUNTIME_CONFIG)
        assert len(result) == 1
        assert result[0]["direction"] == "under"


# ══════════════════════════════════════════════════════════════════════════════
# 4. History Table (market_insight/history_table.py)
# ══════════════════════════════════════════════════════════════════════════════


class TestNormalizeSeriesDates:
    def test_excel_serial_dates(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _normalize_series_dates

        s = pd.Series([45000, 45030, 45060])
        result = _normalize_series_dates(s)
        assert result.notna().all()

    def test_text_dates(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _normalize_series_dates

        s = pd.Series(["2024-01-01", "2024-06-15", "invalid"])
        result = _normalize_series_dates(s)
        assert result.iloc[0] is not pd.NaT
        assert pd.isna(result.iloc[2])

    def test_mixed_types(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _normalize_series_dates

        s = pd.Series([45000, "2024-01-01", None, "not a date"])
        result = _normalize_series_dates(s)
        assert result.notna().sum() >= 2

    def test_empty_series(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _normalize_series_dates

        s = pd.Series([], dtype=float)
        result = _normalize_series_dates(s)
        assert len(result) == 0


class TestGetHeaderRowIndex:
    def test_empty_df_returns_zero(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _get_header_row_index

        df = pd.DataFrame()
        assert _get_header_row_index(df) == 0

    def test_picks_row_with_most_non_null(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _get_header_row_index

        data = [["a", None, None], [None, None, None], ["x", "y", "z"]]
        df = pd.DataFrame(data)
        assert _get_header_row_index(df) == 2

    def test_first_row_best(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _get_header_row_index

        data = [["a", "b", "c", "d"], ["x", "y", None, None]]
        df = pd.DataFrame(data)
        assert _get_header_row_index(df) == 0


class TestBuildRawHeaders:
    def test_generates_headers(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _build_raw_headers

        df = pd.DataFrame([["date", "col_a", "col_b"]])
        result = _build_raw_headers(df, 0)
        assert result == ["date", "col_a", "col_b"]

    def test_empty_values_get_col_names(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _build_raw_headers

        df = pd.DataFrame([[None, "x", None]])
        result = _build_raw_headers(df, 0)
        assert result[0] == "col_1"
        assert result[1] == "x"
        assert result[2] == "col_3"


class TestInferSegmentRole:
    def test_position_zero_is_product_category(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _infer_segment_role

        assert _infer_segment_role(0, ["anything"]) == "product_category"

    def test_metric_keywords(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _infer_segment_role

        assert _infer_segment_role(1, ["到港数量", "进口数量"]) == "metric_name"

    def test_caliber_keywords(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _infer_segment_role

        assert _infer_segment_role(2, ["当月值", "累计值"]) == "caliber"

    def test_default_region_name(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _infer_segment_role

        assert _infer_segment_role(3, ["巴西", "阿根廷"]) == "region_name"


class TestAnalyzeExcelStructure:
    def test_empty_excel(self, tmp_path):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import analyze_excel_structure

        excel_file = tmp_path / "test.xlsx"
        pd.DataFrame().to_excel(excel_file, index=False, sheet_name="Sheet1")
        result = analyze_excel_structure(str(excel_file), "Sheet1")
        assert result["row_count"] == 0
        assert result["segments"] == []

    def test_nonexistent_file_raises(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import analyze_excel_structure

        with pytest.raises(FileNotFoundError):
            analyze_excel_structure("/nonexistent/path.xlsx", "Sheet1")


class TestGetMarketInsightSourceConfigPublic:
    def test_returns_dict(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
            get_market_insight_source_config_public,
        )

        fake_path = Path(__file__).resolve()
        with patch(
            "backend.src.apps.market_insight.infrastructure.data_sources.history_table.get_market_insight_source_config",
            return_value={"excel_path": str(fake_path)},
        ):
            result = get_market_insight_source_config_public()
            assert "excel_path" in result
            assert "last_synced_at" in result

    def test_missing_file_returns_none_mtime(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
            get_market_insight_source_config_public,
        )

        with patch(
            "backend.src.apps.market_insight.infrastructure.data_sources.history_table.get_market_insight_source_config",
            return_value={"excel_path": "/nonexistent/file.xlsx"},
        ):
            result = get_market_insight_source_config_public()
            assert result["last_synced_at"] is None


class TestSyncMarketInsightExcelToSqlite:
    def test_nonexistent_file_raises(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
            sync_market_insight_excel_to_sqlite,
        )

        with pytest.raises(FileNotFoundError):
            sync_market_insight_excel_to_sqlite("/nonexistent/path.xlsx")


class TestReadHistoryTableFromSqlite:
    def test_unsupported_sheet_raises(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
            _read_history_table_from_sqlite,
        )

        with pytest.raises(ValueError, match="不支持的数据源"):
            _read_history_table_from_sqlite("invalid_sheet")


class TestGetAvailableHistorySheets:
    def test_no_db_returns_empty(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
            _get_available_history_sheets,
        )

        with patch(
            "backend.src.apps.market_insight.infrastructure.data_sources.history_table_sync._get_market_insight_db_path",
            return_value=Path("/nonexistent/path.db"),
        ):
            result = _get_available_history_sheets()
            assert result == []


class TestStringParsers:
    def test_normalize_label_text_fullwidth_colon(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _normalize_label_text

        assert _normalize_label_text("A：B") == "A:B"

    def test_normalize_label_text_parens(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _normalize_label_text

        assert _normalize_label_text("（test）") == "(test)"

    def test_format_customs_product_display_with_code(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
            _format_customs_product_display,
        )

        result = _format_customs_product_display("冻牛肉(0202)")
        assert "（" in result
        assert "）" in result

    def test_format_customs_product_no_code(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
            _format_customs_product_display,
        )

        assert _format_customs_product_display("冻牛肉") == "冻牛肉"

    def test_strip_product_code(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
            _strip_customs_product_code,
        )

        assert _strip_customs_product_code("冻牛肉(0202)") == "冻牛肉"

    def test_strip_no_code(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
            _strip_customs_product_code,
        )

        assert _strip_customs_product_code("冻牛肉") == "冻牛肉"


class TestFieldParsers:
    def test_parse_mofcom_field(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _parse_mofcom_field

        result = _parse_mofcom_field("牛肉:到港数量:当期值:合计")
        assert result["sheet_name"] == "商务部"
        assert result["metric_name"] == "到港数量"
        assert result["region_name"] == "合计"
        assert result["unit"] == "吨"

    def test_parse_mofcom_field_too_few_parts(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _parse_mofcom_field

        with pytest.raises(ValueError, match="商务部字段结构不足"):
            _parse_mofcom_field("a:b:c")

    def test_parse_mofcom_price_unit(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _parse_mofcom_field

        result = _parse_mofcom_field("牛肉:进口均价:当期值:合计")
        assert result["unit"] == "美元/吨"

    def test_parse_huiyi_field_basic(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _parse_huiyi_field

        result = _parse_huiyi_field("冻牛肉:进口数量:巴西:当月值")
        assert result["sheet_name"] == "汇易网"
        assert result["metric_name"] == "进口数量"
        assert result["region_name"] == "巴西"
        assert result["caliber"] == "当月值"

    def test_parse_huiyi_field_no_caliber(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _parse_huiyi_field

        result = _parse_huiyi_field("冻牛肉:进口数量:巴西")
        assert result["caliber"] == "当月值"
        assert result["region_name"] == "巴西"

    def test_parse_huiyi_field_caliber_in_parts3(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _parse_huiyi_field

        result = _parse_huiyi_field("冻牛肉:进口数量:当月值")
        assert result["region_name"] == "合计"
        assert result["caliber"] == "当月值"

    def test_parse_huiyi_field_too_few_parts(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _parse_huiyi_field

        with pytest.raises(ValueError, match="汇易网字段结构不足"):
            _parse_huiyi_field("a:b")

    def test_parse_customs_field_basic(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _parse_customs_field

        result = _parse_customs_field("冻牛肉(0202):进口数量:当月值")
        assert result["sheet_name"] == "海关总署"
        assert result["unit"] == "千克"

    def test_parse_customs_field_price(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _parse_customs_field

        result = _parse_customs_field("冻牛肉(0202):进口均价:当月值")
        assert result["unit"] == "元/吨"

    def test_parse_customs_field_too_few_parts(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _parse_customs_field

        with pytest.raises(ValueError, match="海关总署字段结构不足"):
            _parse_customs_field("a:b")

    def test_parse_history_field_name_dispatcher(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _parse_history_field_name

        result = _parse_history_field_name("商务部", "牛肉:到港数量:当期值:合计")
        assert result["sheet_name"] == "商务部"
        result2 = _parse_history_field_name("汇易网", "冻牛肉:进口数量:巴西:当月值")
        assert result2["sheet_name"] == "汇易网"

    def test_parse_history_field_name_unsupported(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _parse_history_field_name

        with pytest.raises(ValueError, match="不支持的数据源"):
            _parse_history_field_name("unknown", "a:b:c:d")


class TestPickExactHistoryColumn:
    def test_finds_matching_column(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _pick_exact_history_column

        cols = ["冻牛肉:进口数量:巴西:当月值", "冻牛肉:进口数量:阿根廷:当月值"]
        result = _pick_exact_history_column(cols, "进口数量", "巴西")
        assert "巴西" in result

    def test_returns_none_when_no_match(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _pick_exact_history_column

        result = _pick_exact_history_column(["col_a"], "进口数量", "巴西")
        assert result is None


class TestInferRegionScope:
    def test_all(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _infer_region_scope

        assert _infer_region_scope("") == "all"

    def test_total(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _infer_region_scope

        assert _infer_region_scope("合计") == "all"

    def test_country(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _infer_region_scope

        assert _infer_region_scope("巴西") == "country"

    def test_province(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _infer_region_scope

        assert _infer_region_scope("北京") == "province"

    def test_province_suffix(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _infer_region_scope

        assert _infer_region_scope("山东省") == "province"


class TestSortPivotColumns:
    def test_total_pushed_to_end(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _sort_pivot_columns

        cols = [{"key": "合计"}, {"key": "巴西"}, {"key": "阿根廷"}]
        result = _sort_pivot_columns(cols)
        assert result[-1]["key"] == "合计"
        assert result[0]["key"] in ("巴西", "阿根廷")


# ══════════════════════════════════════════════════════════════════════════════
# 5. Excel Parser (market_insight/excel_parser.py)
# ══════════════════════════════════════════════════════════════════════════════


class TestReadIfindRaw:
    def test_nonexistent_raises(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.excel_parser import read_ifind_raw

        with pytest.raises(FileNotFoundError):
            read_ifind_raw(Path("/nonexistent.xlsx"))

    def test_reads_valid_excel(self, tmp_path):
        from backend.src.apps.market_insight.infrastructure.data_sources.excel_parser import read_ifind_raw

        f = tmp_path / "data.xlsx"
        pd.DataFrame([[1, 2], [3, 4]]).to_excel(f, index=False, header=False)
        result = read_ifind_raw(f)
        assert not result.empty


class TestBuildDataset:
    def test_basic_dataset(self, tmp_path):
        from backend.src.apps.market_insight.infrastructure.data_sources.excel_parser import (
            build_dataset,
            read_ifind_raw,
        )

        f = tmp_path / "data.xlsx"
        headers = ["date", "进口数量(当月值)", "到港数量(当期值)合计"]
        data = [["info"], headers, ["skip"], ["skip"], ["2024-01-31", 100, 200], ["2024-02-29", 110, 210]]
        pd.DataFrame(data).to_excel(f, index=False, header=False)
        raw = read_ifind_raw(f)
        df = build_dataset(raw)
        assert "date" in df.columns
        assert "is_month_end" in df.columns


class TestPickColumns:
    def test_finds_mapped_columns(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.excel_parser import pick_columns

        df = pd.DataFrame(
            columns=["date", "进口数量(当月值)", "到港数量(当期值)合计", "阿根廷(当月值)", "装船数量(当期值)合计"]
        )
        result = pick_columns(df)
        assert "total_import" in result
        assert "arrive_actual" in result

    def test_no_match_returns_empty(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.excel_parser import pick_columns

        df = pd.DataFrame(columns=["date", "random_col_a", "random_col_b"])
        result = pick_columns(df)
        assert result == {}


class TestGetUsedExcelColumns:
    def test_returns_ordered_values(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.excel_parser import get_used_excel_columns

        mapping = {"total_import": "col_a", "arrive_actual": "col_b", "argentina": "col_c"}
        result = get_used_excel_columns(mapping)
        assert result == ["col_a", "col_b", "col_c"]


# ══════════════════════════════════════════════════════════════════════════════
# 6. Available Columns (market_insight/available_columns.py)
# ══════════════════════════════════════════════════════════════════════════════


class TestGetAvailableTargetColumns:
    def test_no_config_returns_empty(self):
        from backend.src.apps.market_insight.domain import config as cfg_module

        with (
            patch.object(
                cfg_module,
                "get_market_insight_config",
                return_value={"data_source_mode": "custom", "runtime_config": {}},
            ),
            patch.object(cfg_module, "get_market_insight_source_config", return_value={"excel_path": ""}),
        ):
            from backend.src.apps.market_insight.infrastructure.data_sources.available_columns import (
                get_available_target_columns,
            )

            result = get_available_target_columns()
            assert result == []

    def test_nonexistent_excel_returns_empty(self):
        from backend.src.apps.market_insight.domain import config as cfg_module

        with (
            patch.object(
                cfg_module,
                "get_market_insight_config",
                return_value={"data_source_mode": "custom", "runtime_config": {}},
            ),
            patch.object(
                cfg_module, "get_market_insight_source_config", return_value={"excel_path": "/nonexistent/file.xlsx"}
            ),
        ):
            from backend.src.apps.market_insight.infrastructure.data_sources.available_columns import (
                get_available_target_columns,
            )

            result = get_available_target_columns()
            assert result == []

    def test_exception_returns_empty(self, tmp_path):
        from backend.src.apps.market_insight.domain import config as cfg_module

        f = tmp_path / "bad.xlsx"
        f.write_bytes(b"not a valid xlsx")
        with (
            patch.object(
                cfg_module,
                "get_market_insight_config",
                return_value={"data_source_mode": "custom", "runtime_config": {}},
            ),
            patch.object(cfg_module, "get_market_insight_source_config", return_value={"excel_path": str(f)}),
        ):
            from backend.src.apps.market_insight.infrastructure.data_sources.available_columns import (
                get_available_target_columns,
            )

            result = get_available_target_columns()
            assert result == []

    def test_preset_mode_queries_all_sources(self, tmp_path):
        """预置模式应从所有数据源返回指标（商务部/海关总署/汇易网）。"""
        from backend.src.apps.market_insight.domain import config as cfg_module

        # 创建临时 SQLite 数据库
        db_path = tmp_path / "market_insight.db"
        conn = sqlite3.connect(str(db_path))
        conn.execute("""
            CREATE TABLE market_import_monthly (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                source TEXT NOT NULL,
                product_category TEXT,
                metric_name TEXT,
                caliber TEXT,
                region_name TEXT,
                region_scope TEXT DEFAULT '',
                value REAL,
                unit TEXT DEFAULT '吨',
                field_name TEXT DEFAULT '',
                UNIQUE(date, source, product_category, metric_name, caliber, region_name)
            )
        """)
        # 插入商务部数据
        conn.execute(
            "INSERT INTO market_import_monthly (date, source, metric_name, caliber, region_name, value, field_name) "
            "VALUES ('2024-01', 'mofcom', '进口数量', '当月值', '合计', 100.0, '冻牛肉:进口数量:当月值:合计')"
        )
        # 插入海关总署数据
        conn.execute(
            "INSERT INTO market_import_monthly (date, source, metric_name, caliber, region_name, value, field_name) "
            "VALUES ('2024-01', 'customs', '进口数量', '当月值', '合计', 200.0, '0202:进口数量:当月值')"
        )
        # 插入汇易网数据
        conn.execute(
            "INSERT INTO market_import_monthly (date, source, metric_name, caliber, region_name, value, field_name) "
            "VALUES ('2024-01', 'huiyi', '到港数量', '当期合计', '合计', 300.0, '冻牛肉:到港数量:当期合计')"
        )
        conn.commit()
        conn.close()

        with (
            patch.object(
                cfg_module,
                "get_market_insight_config",
                return_value={"data_source_mode": "preset", "runtime_config": {}},
            ),
            patch("backend.src.apps.market_insight.domain.constants.MARKET_INSIGHT_DB_FILE", db_path),
        ):
            from backend.src.apps.market_insight.infrastructure.data_sources.available_columns import (
                get_available_target_columns,
            )

            result = get_available_target_columns()
            assert isinstance(result, list)
            sources = {col["source"] for col in result}
            # 应包含所有 3 个数据源
            assert "商务部" in sources
            assert "海关总署" in sources
            assert "汇易网" in sources
            # 每个指标应包含 col_key, col_label, source, product_category, metric_name, caliber
            for col in result:
                assert "col_key" in col
                assert "col_label" in col
                assert "source" in col
                assert "product_category" in col
                assert "metric_name" in col
                assert "caliber" in col


# ══════════════════════════════════════════════════════════════════════════════
# 7. Performance Logger (market_insight/performance_logger.py)
# ══════════════════════════════════════════════════════════════════════════════


class TestConfigHash:
    def test_deterministic(self):
        from backend.src.apps.market_insight.infrastructure.performance_logger import _config_hash

        cfg = {"min_train_size": 24, "seasonal_period": 12}
        assert _config_hash(cfg) == _config_hash(cfg)

    def test_different_configs_differ(self):
        from backend.src.apps.market_insight.infrastructure.performance_logger import _config_hash

        a = _config_hash({"min_train_size": 24})
        b = _config_hash({"min_train_size": 30})
        assert a != b

    def test_ignores_non_model_keys(self):
        from backend.src.apps.market_insight.infrastructure.performance_logger import _config_hash

        a = _config_hash({"min_train_size": 24, "target_col": "x"})
        b = _config_hash({"min_train_size": 24, "target_col": "y"})
        assert a == b

    def test_length_is_8(self):
        from backend.src.apps.market_insight.infrastructure.performance_logger import _config_hash

        assert len(_config_hash({"a": 1})) == 8


class TestLogModelPerformance:
    def test_writes_to_sqlite(self):
        from backend.src.apps.market_insight.domain.constants import ModelResult
        from backend.src.apps.market_insight.infrastructure.performance_logger import log_model_performance

        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.execute.return_value = mock_cursor
        mock_conn.__enter__.return_value = mock_conn  # _get_conn 用作上下文管理器
        with patch(
            "backend.src.apps.market_insight.infrastructure.performance_logger._get_conn", return_value=mock_conn
        ):
            m = ModelResult(
                model_name="test_model",
                forecast=100.0,
                backtest_mape=5.0,
                backtest_mae=2.0,
                backtest_rmse=3.0,
                predictions=pd.Series(),
                residuals=pd.Series(),
                diagnostics={},
            )
            log_model_performance(
                model=m,
                target_col="total_import",
                data_points=50,
                seasonal_strength=0.8,
                trend_strength=0.5,
                runtime_config={},
            )
            mock_conn.execute.assert_called_once()
            mock_conn.commit.assert_called_once()

    def test_handles_nan_mape(self):
        from backend.src.apps.market_insight.domain.constants import ModelResult
        from backend.src.apps.market_insight.infrastructure.performance_logger import log_model_performance

        mock_conn = MagicMock()
        mock_conn.__enter__.return_value = mock_conn  # _get_conn 用作上下文管理器
        with patch(
            "backend.src.apps.market_insight.infrastructure.performance_logger._get_conn", return_value=mock_conn
        ):
            m = ModelResult(
                model_name="test",
                forecast=100.0,
                backtest_mape=float("nan"),
                backtest_mae=float("nan"),
                backtest_rmse=float("nan"),
                predictions=pd.Series(),
                residuals=pd.Series(),
                diagnostics={},
            )
            log_model_performance(
                model=m,
                target_col="total_import",
                data_points=50,
                seasonal_strength=None,
                trend_strength=None,
                runtime_config={},
            )
            call_args = mock_conn.execute.call_args
            params = call_args[0][1]
            assert params["backtest_mape"] is None

    def test_exception_does_not_raise(self):
        from backend.src.apps.market_insight.domain.constants import ModelResult
        from backend.src.apps.market_insight.infrastructure.performance_logger import log_model_performance

        with patch(
            "backend.src.apps.market_insight.infrastructure.performance_logger._get_conn",
            side_effect=Exception("db fail"),
        ):
            m = ModelResult(
                model_name="test",
                forecast=100.0,
                backtest_mape=5.0,
                backtest_mae=2.0,
                backtest_rmse=3.0,
                predictions=pd.Series(),
                residuals=pd.Series(),
                diagnostics={},
            )
            log_model_performance(
                model=m,
                target_col="total_import",
                data_points=50,
                seasonal_strength=0.5,
                trend_strength=0.5,
                runtime_config={},
            )


# ══════════════════════════════════════════════════════════════════════════════
# 8. Registry (market_insight/registry.py)
# ══════════════════════════════════════════════════════════════════════════════


class TestInsightRegistry:
    def test_register_and_get(self):
        from backend.src.apps.market_insight.domain.registry import InsightRegistry, RegisteredInsightModel

        reg = InsightRegistry()
        entry = RegisteredInsightModel(
            key="test_model",
            label="Test",
            category="baseline",
            description="test",
            uses_autoregression=False,
            requires_exogenous="",
        )
        reg._models["test_model"] = entry
        result = reg.get("test_model")
        assert result.key == "test_model"

    def test_get_missing_raises(self):
        from backend.src.apps.market_insight.domain.registry import InsightRegistry

        reg = InsightRegistry()
        with pytest.raises(KeyError, match="Insight model not found"):
            reg.get("nonexistent")

    def test_get_name_map(self):
        from backend.src.apps.market_insight.domain.registry import InsightRegistry, RegisteredInsightModel

        reg = InsightRegistry()
        reg._models["a"] = RegisteredInsightModel("a", "A", "cat", "", False, "")
        reg._models["b"] = RegisteredInsightModel("b", "B", "cat", "", False, "")
        result = reg.get_name_map()
        assert result["a"] == "A"

    def test_get_meta_map(self):
        from backend.src.apps.market_insight.domain.registry import InsightRegistry, RegisteredInsightModel

        reg = InsightRegistry()
        reg._models["m"] = RegisteredInsightModel("m", "M", "regression", "", True, "")
        result = reg.get_meta_map()
        assert "M" in result
        assert result["M"]["family"] == "regression"
        assert result["M"]["uses_autoregression"] is True

    def test_build_model(self):
        from backend.src.apps.market_insight.domain.registry import (
            BaseInsightModel,
            InsightRegistry,
            RegisteredInsightModel,
        )

        class DummyModel(BaseInsightModel):
            model_key = "dummy"
            label = "Dummy"
            category = "baseline"
            auto_register = True

            def backtest(self, monthly_df, target_col, runtime_config):
                pass

            def forecast_step(self, values, model_result, runtime_config, monthly_df):
                return 0.0

        reg = InsightRegistry()
        reg._models["dummy"] = RegisteredInsightModel("dummy", "Dummy", "baseline", "", False, "", model_cls=DummyModel)
        instance = reg.build("dummy")
        assert isinstance(instance, DummyModel)

    def test_build_no_class_raises(self):
        from backend.src.apps.market_insight.domain.registry import InsightRegistry, RegisteredInsightModel

        reg = InsightRegistry()
        reg._models["noclass"] = RegisteredInsightModel("noclass", "NoClass", "cat", "", False, "", model_cls=None)
        with pytest.raises(ValueError, match="has no class registered"):
            reg.build("noclass")

    def test_get_eligible_models(self):
        from backend.src.apps.market_insight.domain.registry import (
            BaseInsightModel,
            InsightRegistry,
            RegisteredInsightModel,
        )

        class EligibleModel(BaseInsightModel):
            model_key = "eligible"
            label = "Eligible"
            category = "baseline"
            auto_register = True

            def backtest(self, monthly_df, target_col, runtime_config):
                pass

            def forecast_step(self, values, model_result, runtime_config, monthly_df):
                return 0.0

        reg = InsightRegistry()
        reg._models["eligible"] = RegisteredInsightModel(
            "eligible", "Eligible", "baseline", "", False, "", model_cls=EligibleModel
        )
        df = pd.DataFrame({"date": pd.date_range("2022-01", periods=30, freq="MS"), "total_import": range(30)})
        result = reg.get_eligible_models(df, "total_import", {})
        assert "eligible" in result

    def test_list_models_sorted(self):
        from backend.src.apps.market_insight.domain.registry import InsightRegistry, RegisteredInsightModel

        reg = InsightRegistry()
        reg._models["z"] = RegisteredInsightModel("z", "Z", "ensemble", "", False, "")
        reg._models["a"] = RegisteredInsightModel("a", "A", "baseline", "", False, "")
        reg._discovered = True  # prevent autodiscover
        result = reg.list_models()
        assert result[0].key == "a"


class TestRegisteredInsightModel:
    def test_defaults(self):
        from backend.src.apps.market_insight.domain.registry import RegisteredInsightModel

        entry = RegisteredInsightModel(
            key="k", label="L", category="cat", description="d", uses_autoregression=False, requires_exogenous=""
        )
        assert entry.auto_register is True
        assert entry.model_cls is None
        assert entry.scenario_tags == []
        assert entry.lifecycle == "stable"


class TestBaseInsightModel:
    def test_get_param_schema_default(self):
        from backend.src.apps.market_insight.domain.registry import BaseInsightModel

        assert BaseInsightModel.get_param_schema() == {"groups": []}

    def test_get_model_info(self):
        from backend.src.apps.market_insight.domain.registry import BaseInsightModel

        info = BaseInsightModel.get_model_info()
        assert info["key"] == "base"
        assert info["label"] == "Base"
        assert info["uses_autoregression"] is False

    def test_is_eligible_default(self):
        from backend.src.apps.market_insight.domain.registry import BaseInsightModel

        class ConcreteModel(BaseInsightModel):
            model_key = "concrete"
            label = "Concrete"
            category = "test"

            def backtest(self, monthly_df, target_col, runtime_config):
                pass

            def forecast_step(self, values, model_result, runtime_config, monthly_df):
                return 0.0

        df = pd.DataFrame()
        assert ConcreteModel().is_eligible(df, "col", {}) is True


class TestRegisterInsightModelDecorator:
    def test_registers_model(self):
        from backend.src.apps.market_insight.domain.registry import BaseInsightModel, InsightRegistry

        reg = InsightRegistry()

        class TestModel(BaseInsightModel):
            model_key = "decorated_test"
            label = "Decorated"
            category = "test"
            auto_register = True

            def backtest(self, monthly_df, target_col, runtime_config):
                pass

            def forecast_step(self, values, model_result, runtime_config, monthly_df):
                return 0.0

        result = reg.register(TestModel)
        assert result is TestModel
        assert "decorated_test" in reg._models


# ══════════════════════════════════════════════════════════════════════════════
# 9. Cross-cutting / edge cases
# ══════════════════════════════════════════════════════════════════════════════


class TestBuildHistoryTable:
    def test_returns_rows_with_month_and_values(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_history_table

        dates = pd.date_range("2024-01-01", periods=6, freq="MS")
        df = pd.DataFrame(
            {
                "date": dates,
                "total_import": range(100, 106),
                "arrive_actual": range(80, 86),
            }
        )
        result = build_history_table(df, 3, "total_import")
        assert len(result) == 3
        assert "month" in result[0]
        assert "values" in result[0]
        assert result[0]["values"]["total_import"] == 103


class TestBuildDynamicFieldPayload:
    def test_basic_payload(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_dynamic_field_payload

        dates = pd.date_range("2024-01-01", periods=6, freq="MS")
        df = pd.DataFrame(
            {
                "date": dates,
                "total_import": range(100, 106),
                "arrive_actual": range(80, 86),
            }
        )
        mapping = {"total_import": "总计进口", "arrive_actual": "到港当期合计"}
        groups, fields = build_dynamic_field_payload(df, mapping, 3)
        assert isinstance(groups, list)
        assert isinstance(fields, list)


class TestBuildTotalLineRows:
    def test_returns_rows(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_total_line_rows

        dates = pd.date_range("2024-01-01", periods=6, freq="MS")
        df = pd.DataFrame({"date": dates, "total_import": range(100, 106)})
        forecast_rows = [{"month": "2024-07", "country": "total_import", "forecast_value": 110.0}]
        result = build_total_line_rows(df, 3, forecast_rows, "total_import")
        assert len(result) >= 3
        months = [r["month"] for r in result]
        assert "2024-07" in months


class TestBuildCountryLineRows:
    def test_returns_rows(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_country_line_rows

        dates = pd.date_range("2024-01-01", periods=6, freq="MS")
        df = pd.DataFrame(
            {
                "date": dates,
                "total_import": range(100, 106),
                "brazil": range(50, 56),
                "argentina": range(30, 36),
            }
        )
        forecast_rows = [{"month": "2024-07", "country": "brazil", "forecast_value": 55.0}]
        result = build_country_line_rows(df, 3, forecast_rows, "total_import")
        assert len(result) >= 3


class TestBuildForecastVersion:
    def test_returns_dict_with_version_id(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_forecast_version
        from backend.src.apps.market_insight.domain.constants import DEFAULT_RUNTIME_CONFIG, ModelResult

        m = ModelResult("test", 100.0, 5.0, 2.0, 3.0, pd.Series(), pd.Series(), {})
        interval = {"lower_bound": 95.0, "upper_bound": 105.0}
        scenarios = []
        result = build_forecast_version(
            "2024-07", "2024-06", "auto", 18, 1, m, interval, scenarios, DEFAULT_RUNTIME_CONFIG
        )
        assert "version_id" in result
        assert "forecast_snapshot" in result
        assert result["adopted"] in (False, 0)


class TestBuildSavedVersionList:
    def test_current_first(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_saved_version_list
        from backend.src.apps.market_insight.domain.constants import DEFAULT_RUNTIME_CONFIG

        current = {"version_id": "v1"}
        with patch(
            "backend.src.apps.market_insight.infrastructure.builders.version_builder.load_forecast_versions",
            return_value=[],
        ):
            result = build_saved_version_list(current, DEFAULT_RUNTIME_CONFIG)
            assert result[0]["version_id"] == "v1"


class TestBuildSelectedModelInterpretation:
    def test_returns_bullets(self):
        from backend.src.apps.market_insight.application.services.result_builder import (
            build_selected_model_interpretation,
        )
        from backend.src.apps.market_insight.domain import registry as reg_module
        from backend.src.apps.market_insight.domain.constants import ModelResult

        m = ModelResult(
            "test",
            100.0,
            5.0,
            2.0,
            3.0,
            pd.Series(),
            pd.Series(),
            {"parameter_explanations": [{"name": "p1", "value": "1.0", "meaning": "test param"}]},
        )
        with patch.object(reg_module, "insight_registry") as mock_reg:
            mock_reg.get_meta_map.return_value = {"test": {"family": "baseline", "uses_autoregression": False}}
            result = build_selected_model_interpretation(m, "2024-07", "中可信")
        assert "bullets" in result
        assert len(result["bullets"]) >= 4


class TestBuildResearchSummaryText:
    def test_contains_model_name(self):
        from backend.src.apps.market_insight.application.services.result_builder import build_research_summary_text
        from backend.src.apps.market_insight.domain.constants import ModelResult, SeriesDiagnostics

        m = ModelResult("test_model", 1000.0, 5.0, 2.0, 3.0, pd.Series(), pd.Series(), {})
        diags = [SeriesDiagnostics("x", 24, 100, 10, 0.1, 0.05, 0.3, 0.1, 0.5, 0.8, True)]
        text = build_research_summary_text(m, pd.Series(), diags, ["a"], ["b"], {}, "2024-07", "高可信")
        assert "test_model" in text
        assert "2024-07" in text


class TestRunBackcastForTarget:
    def test_missing_month(self):
        from backend.src.apps.market_insight.application.services.result_builder import run_backcast_for_target
        from backend.src.apps.market_insight.domain.constants import DEFAULT_RUNTIME_CONFIG

        dates = pd.date_range("2024-01-01", periods=12, freq="MS")
        df = pd.DataFrame({"date": dates, "total_import": range(100, 112)})
        result = run_backcast_for_target(df, "auto", "2025-06", DEFAULT_RUNTIME_CONFIG)
        assert result["status"] == "missing"

    def test_insufficient_history(self):
        from backend.src.apps.market_insight.application.services.result_builder import run_backcast_for_target
        from backend.src.apps.market_insight.domain.constants import DEFAULT_RUNTIME_CONFIG

        dates = pd.date_range("2024-01-01", periods=12, freq="MS")
        df = pd.DataFrame({"date": dates, "total_import": range(100, 112)})
        result = run_backcast_for_target(df, "auto", "2024-03", DEFAULT_RUNTIME_CONFIG)
        assert result["status"] == "insufficient_history"


class TestJsonSafeHelper:
    def test_handles_nan(self):
        from backend.src.apps.market_insight.domain.constants import _json_safe

        assert _json_safe(float("nan")) is None

    def test_handles_np_int(self):
        from backend.src.apps.market_insight.domain.constants import _json_safe

        assert _json_safe(np.int64(42)) == 42

    def test_handles_pd_timestamp(self):
        from backend.src.apps.market_insight.domain.constants import _json_safe

        ts = pd.Timestamp("2024-01-15")
        assert _json_safe(ts) == "2024-01-15"

    def test_handles_nested_dict(self):
        from backend.src.apps.market_insight.domain.constants import _json_safe

        result = _json_safe({"a": float("nan"), "b": [np.int64(1)]})
        assert result["a"] is None
        assert result["b"][0] == 1
