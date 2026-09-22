"""
单元测试: backend/src/apps/backtest/infrastructure/backtrader_engine/data_feeds.py

覆盖要点：
- get_data_source_name
- _generate_symbol_seed（确定性哈希）
- _generate_mock_data（模拟数据生成）
- _normalize_price_df（数据标准化）
- _convert_to_bt_datafeed（DataFrame → bt 数据源）
- _augment_mock_columns（模拟数据增强）
- get_available_indicators
"""

import hashlib
from unittest.mock import MagicMock, patch

import pandas as pd

# ── get_data_source_name 测试 ───────────────────────────────────────────────


class TestGetDataSourceName:
    def test_returns_string(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import get_data_source_name

        name = get_data_source_name()
        assert isinstance(name, str)
        assert name in ("xtquant", "akshare")


# ── _generate_symbol_seed 测试 ──────────────────────────────────────────────


class TestGenerateSymbolSeed:
    def test_deterministic(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _generate_symbol_seed

        assert _generate_symbol_seed("000001.SZ") == _generate_symbol_seed("000001.SZ")

    def test_different_for_different_symbols(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _generate_symbol_seed

        assert _generate_symbol_seed("000001.SZ") != _generate_symbol_seed("600036.SH")

    def test_matches_md5(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _generate_symbol_seed

        symbol = "000001.SZ"
        expected = int(hashlib.md5(symbol.encode("utf-8")).hexdigest()[:8], 16)
        assert _generate_symbol_seed(symbol) == expected

    def test_empty_string(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _generate_symbol_seed

        seed = _generate_symbol_seed("")
        assert isinstance(seed, int)


# ── _generate_mock_data 测试 ────────────────────────────────────────────────


class TestGenerateMockData:
    def test_returns_dataframe(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _generate_mock_data

        df = _generate_mock_data("000001.SZ", "2024-01-01", "2024-01-31")
        assert isinstance(df, pd.DataFrame)
        assert len(df) > 0

    def test_has_required_columns(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _generate_mock_data

        df = _generate_mock_data("000001.SZ", "2024-01-01", "2024-01-31")
        for col in ["datetime", "open", "high", "low", "close", "volume"]:
            assert col in df.columns

    def test_deterministic(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _generate_mock_data

        df1 = _generate_mock_data("000001.SZ", "2024-01-01", "2024-01-31")
        df2 = _generate_mock_data("000001.SZ", "2024-01-01", "2024-01-31")
        pd.testing.assert_frame_equal(df1, df2)

    def test_default_dates(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _generate_mock_data

        df = _generate_mock_data("000001.SZ")
        assert len(df) > 200  # ~250 business days in 2024

    def test_custom_date_range(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _generate_mock_data

        df = _generate_mock_data("000001.SZ", "2024-06-01", "2024-06-10")
        assert len(df) >= 1

    def test_price_data_valid(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _generate_mock_data

        df = _generate_mock_data("000001.SZ", "2024-01-01", "2024-01-31")
        assert (df["high"] >= df["low"]).all()
        assert (df["close"] > 0).all()
        assert (df["open"] > 0).all()
        assert (df["volume"] >= 0).all()


# ── _normalize_price_df 测试 ───────────────────────────────────────────────


class TestNormalizePriceDf:
    def test_none_input(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _normalize_price_df

        assert _normalize_price_df(None) is None

    def test_empty_input(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _normalize_price_df

        assert _normalize_price_df(pd.DataFrame()) is None

    def test_english_columns(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _normalize_price_df

        df = pd.DataFrame(
            {
                "datetime": pd.date_range("2024-01-01", periods=5),
                "open": [10, 11, 12, 13, 14],
                "close": [11, 12, 13, 14, 15],
                "high": [12, 13, 14, 15, 16],
                "low": [9, 10, 11, 12, 13],
                "volume": [1000] * 5,
            }
        )
        result = _normalize_price_df(df)
        assert result is not None
        assert len(result) == 5
        assert list(result.columns) == ["datetime", "open", "close", "high", "low", "volume"]

    def test_chinese_columns(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _normalize_price_df

        df = pd.DataFrame(
            {
                "日期": pd.date_range("2024-01-01", periods=5),
                "开盘": [10, 11, 12, 13, 14],
                "收盘": [11, 12, 13, 14, 15],
                "最高": [12, 13, 14, 15, 16],
                "最低": [9, 10, 11, 12, 13],
                "成交量": [1000] * 5,
            }
        )
        result = _normalize_price_df(df)
        assert result is not None
        assert "datetime" in result.columns
        assert "open" in result.columns

    def test_missing_columns(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _normalize_price_df

        df = pd.DataFrame(
            {
                "datetime": pd.date_range("2024-01-01", periods=5),
                "open": [10] * 5,
            }
        )
        result = _normalize_price_df(df)
        assert result is None

    def test_non_numeric_values(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _normalize_price_df

        df = pd.DataFrame(
            {
                "datetime": pd.date_range("2024-01-01", periods=5),
                "open": [10, "abc", 12, 13, 14],
                "close": [11, 12, 13, 14, 15],
                "high": [12, 13, 14, 15, 16],
                "low": [9, 10, 11, 12, 13],
                "volume": [1000] * 5,
            }
        )
        result = _normalize_price_df(df)
        assert result is not None
        # Row with "abc" should be dropped
        assert len(result) < 5

    def test_sorted_by_datetime(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _normalize_price_df

        dates = pd.date_range("2024-01-05", periods=5).tolist()[::-1]
        df = pd.DataFrame(
            {
                "datetime": dates,
                "open": [10, 11, 12, 13, 14],
                "close": [11, 12, 13, 14, 15],
                "high": [12, 13, 14, 15, 16],
                "low": [9, 10, 11, 12, 13],
                "volume": [1000] * 5,
            }
        )
        result = _normalize_price_df(df)
        assert result["datetime"].is_monotonic_increasing


# ── _convert_to_bt_datafeed 测试 ───────────────────────────────────────────


class TestConvertToBtDatafeed:
    def test_basic_conversion(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _convert_to_bt_datafeed

        df = pd.DataFrame(
            {
                "datetime": pd.date_range("2024-01-01", periods=10),
                "open": range(10, 20),
                "high": range(11, 21),
                "low": range(9, 19),
                "close": range(10, 20),
                "volume": [1000] * 10,
            }
        )
        feed = _convert_to_bt_datafeed(df)
        assert feed is not None
        assert len(feed.p.dataname) == 10

    def test_with_extra_columns(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _convert_to_bt_datafeed

        df = pd.DataFrame(
            {
                "datetime": pd.date_range("2024-01-01", periods=10),
                "open": range(10, 20),
                "high": range(11, 21),
                "low": range(9, 19),
                "close": range(10, 20),
                "volume": [1000] * 10,
                "pure_bond_value": range(8, 18),
                "convert_value": range(11, 21),
            }
        )
        feed = _convert_to_bt_datafeed(df)
        assert feed is not None

    def test_adds_openinterest_if_missing(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _convert_to_bt_datafeed

        df = pd.DataFrame(
            {
                "datetime": pd.date_range("2024-01-01", periods=5),
                "open": range(5),
                "high": range(1, 6),
                "low": range(0, 5),
                "close": range(2, 7),
                "volume": [100] * 5,
            }
        )
        feed = _convert_to_bt_datafeed(df)
        assert feed is not None

    def test_filters_zero_close(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _convert_to_bt_datafeed

        df = pd.DataFrame(
            {
                "datetime": pd.date_range("2024-01-01", periods=5),
                "open": [10, 0, 10, 10, 10],
                "high": [11, 0, 11, 11, 11],
                "low": [9, 0, 9, 9, 9],
                "close": [10, 0, 10, 10, 10],
                "volume": [100] * 5,
            }
        )
        feed = _convert_to_bt_datafeed(df)
        assert len(feed.p.dataname) == 4  # zero close row dropped


# ── _augment_mock_columns 测试 ──────────────────────────────────────────────


class TestAugmentMockColumns:
    def test_adds_extra_columns(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import (
            _augment_mock_columns,
            _generate_mock_data,
        )

        df = _generate_mock_data("000001.SZ", "2024-01-01", "2024-01-10")
        augmented = _augment_mock_columns(df, "000001.SZ")
        extra_cols = [
            "openinterest",
            "pure_bond_value",
            "convert_value",
            "pure_bond_premium_rate",
            "convert_premium_rate",
            "put_call",
            "fear_greed",
            "vix",
            "sentiment",
        ]
        for col in extra_cols:
            assert col in augmented.columns

    def test_none_input(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _augment_mock_columns

        result = _augment_mock_columns(None, "000001.SZ")
        assert result is None

    def test_empty_input(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _augment_mock_columns

        result = _augment_mock_columns(pd.DataFrame(), "000001.SZ")
        assert result.empty


# ── get_available_indicators 测试 ───────────────────────────────────────────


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

    def test_contains_expected_indicators(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import get_available_indicators

        indicators = get_available_indicators()
        ids = [i["id"] for i in indicators]
        assert "ma_fast" in ids
        assert "ma_slow" in ids
        assert "boll_upper" in ids
        assert "rsi" in ids


# ── create_data_feed 测试 ──────────────────────────────────────────────────


class TestCreateDataFeed:
    @patch("backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds._fetch_kline_data")
    def test_returns_none_on_empty_data(self, mock_fetch):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import create_data_feed

        mock_fetch.return_value = None
        result = create_data_feed("000001.SZ")
        assert result is None

    @patch("backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds._fetch_kline_data")
    def test_returns_none_on_exception(self, mock_fetch):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import create_data_feed

        mock_fetch.side_effect = Exception("error")
        result = create_data_feed("000001.SZ")
        assert result is None

    @patch("backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds._fetch_kline_data")
    @patch("backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds._convert_to_bt_datafeed")
    def test_returns_feed_on_valid_data(self, mock_convert, mock_fetch):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import create_data_feed

        df = pd.DataFrame(
            {
                "datetime": pd.date_range("2024-01-01", periods=5),
                "open": range(5),
                "high": range(1, 6),
                "low": range(0, 5),
                "close": range(2, 7),
                "volume": [100] * 5,
            }
        )
        mock_fetch.return_value = df
        mock_convert.return_value = MagicMock()

        result = create_data_feed("000001.SZ")
        assert result is not None


# ── create_multi_symbol_mock_feeds 测试 ─────────────────────────────────────


class TestCreateMultiSymbolMockFeeds:
    def test_returns_list(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import create_multi_symbol_mock_feeds

        feeds = create_multi_symbol_mock_feeds(["000001.SZ", "600036.SH"])
        assert isinstance(feeds, list)
        assert len(feeds) == 2

    def test_feeds_have_symbol_and_data(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import create_multi_symbol_mock_feeds

        feeds = create_multi_symbol_mock_feeds(["000001.SZ"])
        symbol, feed = feeds[0]
        assert symbol == "000001.SZ"
        assert feed is not None
