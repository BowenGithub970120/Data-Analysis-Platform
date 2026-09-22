"""data_profiles, data_feeds, data_profile_providers 模块测试。

从 test_backtrader_misc_boost.py 拆分而来（原文件 2489 行，按功能模块拆分）。
"""

import logging

import pandas as pd
import pytest

logger = logging.getLogger(__name__)


# --- data_profiles.py ---


class TestDataProfileSpec:
    """Tests for DataProfileSpec dataclass."""

    def test_frozen(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profiles import DataProfileSpec

        spec = DataProfileSpec(profile_id="test", required_columns=["a", "b"])
        with pytest.raises(AttributeError):
            spec.profile_id = "new"

    def test_defaults(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profiles import DataProfileSpec

        spec = DataProfileSpec(profile_id="t", required_columns=["x"])
        assert spec.supports_real_data is False
        assert spec.description == ""


class TestDataProfileRegistry:
    """Tests for DATA_PROFILE_REGISTRY."""

    def test_registry_has_ohlcv(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profiles import DATA_PROFILE_REGISTRY

        assert "ohlcv" in DATA_PROFILE_REGISTRY

    def test_registry_has_bond_premium(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profiles import DATA_PROFILE_REGISTRY

        assert "bond_premium" in DATA_PROFILE_REGISTRY
        assert "pure_bond_value" in DATA_PROFILE_REGISTRY["bond_premium"].required_columns

    def test_registry_has_sentiment(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profiles import DATA_PROFILE_REGISTRY

        assert "fear_greed_sentiment" in DATA_PROFILE_REGISTRY

    def test_get_data_profile_spec_default(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profiles import get_data_profile_spec

        spec = get_data_profile_spec(None)
        assert spec.profile_id == "ohlcv"

    def test_get_data_profile_spec_empty_string(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profiles import get_data_profile_spec

        spec = get_data_profile_spec("")
        assert spec.profile_id == "ohlcv"

    def test_get_data_profile_spec_whitespace(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profiles import get_data_profile_spec

        spec = get_data_profile_spec("  ")
        assert spec.profile_id == "ohlcv"

    def test_get_data_profile_spec_unknown(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profiles import get_data_profile_spec

        spec = get_data_profile_spec("nonexistent")
        assert spec.profile_id == "ohlcv"

    def test_get_data_profile_spec_existing(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profiles import get_data_profile_spec

        spec = get_data_profile_spec("bond_premium")
        assert spec.profile_id == "bond_premium"


class TestDefaultRequiredColumns:
    def test_default_required_columns(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profiles import DEFAULT_REQUIRED_COLUMNS

        assert "open" in DEFAULT_REQUIRED_COLUMNS
        assert "high" in DEFAULT_REQUIRED_COLUMNS
        assert "low" in DEFAULT_REQUIRED_COLUMNS
        assert "close" in DEFAULT_REQUIRED_COLUMNS
        assert "volume" in DEFAULT_REQUIRED_COLUMNS


# --- data_feeds.py ---


class TestGenerateSymbolSeed:
    def test_deterministic(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _generate_symbol_seed

        assert _generate_symbol_seed("000001.SZ") == _generate_symbol_seed("000001.SZ")
        assert _generate_symbol_seed("000001.SZ") != _generate_symbol_seed("600000.SH")

    def test_returns_int(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _generate_symbol_seed

        assert isinstance(_generate_symbol_seed("test"), int)


class TestGenerateMockData:
    def test_returns_dataframe(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _generate_mock_data

        df = _generate_mock_data("TEST.SZ", "2024-01-01", "2024-03-31")
        assert isinstance(df, pd.DataFrame)
        assert not df.empty

    def test_required_columns(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _generate_mock_data

        df = _generate_mock_data("TEST.SZ", "2024-01-01", "2024-03-31")
        for col in ["datetime", "open", "high", "low", "close", "volume"]:
            assert col in df.columns

    def test_deterministic_for_same_symbol(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _generate_mock_data

        df1 = _generate_mock_data("TEST.SZ", "2024-01-01", "2024-01-31")
        df2 = _generate_mock_data("TEST.SZ", "2024-01-01", "2024-01-31")
        pd.testing.assert_frame_equal(df1, df2)

    def test_sorted_by_datetime(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _generate_mock_data

        df = _generate_mock_data("TEST.SZ", "2024-01-01", "2024-03-31")
        assert df["datetime"].is_monotonic_increasing


class TestNormalizePriceDf:
    def test_normalizes_chinese_columns(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _normalize_price_df

        df = pd.DataFrame(
            {
                "日期": ["2024-01-01"],
                "开盘": [10.0],
                "收盘": [11.0],
                "最高": [12.0],
                "最低": [9.0],
                "成交量": [1000],
            }
        )
        result = _normalize_price_df(df)
        assert result is not None
        assert "datetime" in result.columns
        assert "open" in result.columns
        assert "close" in result.columns

    def test_normalizes_english_columns(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _normalize_price_df

        df = pd.DataFrame(
            {
                "date": ["2024-01-01"],
                "open": [10.0],
                "close": [11.0],
                "high": [12.0],
                "low": [9.0],
                "volume": [1000],
            }
        )
        result = _normalize_price_df(df)
        assert result is not None
        assert "datetime" in result.columns

    def test_returns_none_for_missing_columns(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _normalize_price_df

        df = pd.DataFrame({"date": ["2024-01-01"], "open": [10.0]})
        result = _normalize_price_df(df)
        assert result is None

    def test_returns_none_for_empty_df(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _normalize_price_df

        result = _normalize_price_df(pd.DataFrame())
        assert result is None

    def test_returns_none_for_none(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _normalize_price_df

        result = _normalize_price_df(None)
        assert result is None


class TestAugmentMockColumns:
    def test_adds_extra_columns(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import (
            _augment_mock_columns,
            _generate_mock_data,
        )

        df = _generate_mock_data("TEST.SZ", "2024-01-01", "2024-01-31")
        augmented = _augment_mock_columns(df, "TEST.SZ")
        assert "pure_bond_value" in augmented.columns
        assert "convert_value" in augmented.columns
        assert "pure_bond_premium_rate" in augmented.columns
        assert "convert_premium_rate" in augmented.columns
        assert "put_call" in augmented.columns
        assert "fear_greed" in augmented.columns
        assert "vix" in augmented.columns
        assert "sentiment" in augmented.columns
        assert "openinterest" in augmented.columns

    def test_none_returns_none(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _augment_mock_columns

        assert _augment_mock_columns(None, "TEST") is None

    def test_empty_returns_empty(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _augment_mock_columns

        result = _augment_mock_columns(pd.DataFrame(), "TEST")
        assert result.empty


class TestGetAvailableIndicators:
    def test_returns_list(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import get_available_indicators

        indicators = get_available_indicators()
        assert isinstance(indicators, list)
        assert len(indicators) > 0

    def test_indicator_structure(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import get_available_indicators

        indicators = get_available_indicators()
        for ind in indicators:
            assert "id" in ind
            assert "name" in ind
            assert "type" in ind
            assert "color" in ind


class TestGetDataSourceName:
    def test_returns_string(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import get_data_source_name

        name = get_data_source_name()
        assert name in ("xtquant", "akshare")


# --- data_profile_providers.py ---


class TestProviderLoadResult:
    def test_creation(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profile_providers import ProviderLoadResult

        df = pd.DataFrame({"a": [1, 2]})
        result = ProviderLoadResult(dataframe=df, source="test", is_mock=True)
        assert result.is_mock is True
        assert result.source == "test"


class TestProviderNotReadyError:
    def test_is_runtime_error(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profile_providers import (
            ProviderNotReadyError,
        )

        with pytest.raises(ProviderNotReadyError):
            raise ProviderNotReadyError("test error")


class TestNormalizeBondPremiumDf:
    def test_normalizes_chinese_bond_columns(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profile_providers import (
            _normalize_bond_premium_df,
        )

        df = pd.DataFrame(
            {
                "日期": ["2024-01-01", "2024-01-02"],
                "开盘": [100.0, 101.0],
                "收盘": [101.0, 102.0],
                "最高": [102.0, 103.0],
                "最低": [99.0, 100.0],
                "成交量": [1000, 2000],
                "纯债价值": [90.0, 90.5],
                "转股价值": [95.0, 95.5],
                "纯债溢价率": [10.0, 10.5],
                "转股溢价率": [5.0, 5.5],
            }
        )
        result = _normalize_bond_premium_df(df)
        assert "datetime" in result.columns
        assert "pure_bond_value" in result.columns
        assert len(result) == 2

    def test_raises_on_missing_columns(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profile_providers import (
            ProviderNotReadyError,
            _normalize_bond_premium_df,
        )

        df = pd.DataFrame({"date": ["2024-01-01"], "open": [100.0]})
        with pytest.raises(ProviderNotReadyError):
            _normalize_bond_premium_df(df)

    def test_raises_on_empty_after_normalize(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profile_providers import (
            ProviderNotReadyError,
            _normalize_bond_premium_df,
        )

        df = pd.DataFrame(
            {
                "日期": [None],
                "开盘": [None],
                "收盘": [None],
                "最高": [None],
                "最低": [None],
                "成交量": [0],
                "纯债价值": [None],
                "转股价值": [None],
                "纯债溢价率": [None],
                "转股溢价率": [None],
            }
        )
        with pytest.raises(ProviderNotReadyError):
            _normalize_bond_premium_df(df)
