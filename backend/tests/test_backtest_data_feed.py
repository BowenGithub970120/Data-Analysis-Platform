"""测试数据馈送模块

覆盖 infrastructure/data_feed.py 的所有函数。
使用 Mock 隔离外部依赖。
"""

import os
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


class TestGetDataFeed(unittest.TestCase):
    """测试 get_data_feed 函数（单标的）"""

    @patch("backend.src.apps.backtest.infrastructure.data_feed._DATA_FEEDS_AVAILABLE", True)
    @patch("backend.src.apps.backtest.infrastructure.data_feed.create_data_feed")
    def test_get_data_feed_success(self, mock_create_feed):
        """测试成功获取数据馈送"""
        from backend.src.apps.backtest.infrastructure.data_feed import get_data_feed

        mock_feed = MagicMock()
        mock_create_feed.return_value = mock_feed

        result = get_data_feed("000001.SZ", "2024-01-01", "2024-12-31")

        assert result == mock_feed
        mock_create_feed.assert_called_once()
        call_kwargs = mock_create_feed.call_args.kwargs
        assert call_kwargs["symbol"] == "000001.SZ"
        assert call_kwargs["start_date"] == "2024-01-01"
        assert call_kwargs["end_date"] == "2024-12-31"

    @patch("backend.src.apps.backtest.infrastructure.data_feed._DATA_FEEDS_AVAILABLE", False)
    def test_get_data_feed_module_unavailable(self):
        """测试模块不可用时返回 None"""
        from backend.src.apps.backtest.infrastructure.data_feed import get_data_feed

        result = get_data_feed("000001.SZ", "2024-01-01", "2024-12-31")
        assert result is None

    @patch("backend.src.apps.backtest.infrastructure.data_feed._DATA_FEEDS_AVAILABLE", True)
    @patch("backend.src.apps.backtest.infrastructure.data_feed.create_data_feed")
    def test_get_data_feed_with_period(self, mock_create_feed):
        """测试指定周期参数"""
        from backend.src.apps.backtest.infrastructure.data_feed import get_data_feed

        mock_feed = MagicMock()
        mock_create_feed.return_value = mock_feed

        get_data_feed("000001.SZ", "2024-01-01", "2024-12-31", period="1h")

        mock_create_feed.assert_called_once()
        assert mock_create_feed.call_args.kwargs["period"] == "1h"

    @patch("backend.src.apps.backtest.infrastructure.data_feed._DATA_FEEDS_AVAILABLE", True)
    @patch("backend.src.apps.backtest.infrastructure.data_feed.create_data_feed")
    def test_get_data_feed_exception_handling(self, mock_create_feed):
        """测试异常处理"""
        from backend.src.apps.backtest.infrastructure.data_feed import get_data_feed

        mock_create_feed.side_effect = Exception("数据获取失败")

        with patch("backend.src.apps.backtest.infrastructure.data_feed.logger") as mock_logger:
            result = get_data_feed("000001.SZ", "2024-01-01", "2024-12-31")

            assert result is None
            mock_logger.error.assert_called_once()


class TestGetMultiDataFeeds(unittest.TestCase):
    """测试 get_multi_data_feeds 函数"""

    @patch("backend.src.apps.backtest.infrastructure.data_feed._DATA_FEEDS_AVAILABLE", True)
    @patch("backend.src.apps.backtest.infrastructure.data_feed.create_multi_symbol_mock_feeds")
    def test_get_multi_data_feeds_success(self, mock_create_feeds):
        """测试成功获取多个数据馈送"""
        from backend.src.apps.backtest.infrastructure.data_feed import get_multi_data_feeds

        mock_result = [("000001.SZ", MagicMock()), ("600000.SH", MagicMock())]
        mock_create_feeds.return_value = mock_result

        result = get_multi_data_feeds(["000001.SZ", "600000.SH"], "2024-01-01", "2024-12-31")

        assert len(result) == 2
        assert result[0][0] == "000001.SZ"
        mock_create_feeds.assert_called_once_with(
            symbols=["000001.SZ", "600000.SH"],
            start_date="2024-01-01",
            end_date="2024-12-31",
        )

    @patch("backend.src.apps.backtest.infrastructure.data_feed._DATA_FEEDS_AVAILABLE", False)
    def test_get_multi_data_feeds_module_unavailable(self):
        """测试模块不可用时返回空列表"""
        from backend.src.apps.backtest.infrastructure.data_feed import get_multi_data_feeds

        result = get_multi_data_feeds(["000001.SZ", "600000.SH"], "2024-01-01", "2024-12-31")
        assert result == []

    @patch("backend.src.apps.backtest.infrastructure.data_feed._DATA_FEEDS_AVAILABLE", True)
    @patch("backend.src.apps.backtest.infrastructure.data_feed.create_multi_symbol_mock_feeds")
    def test_get_multi_data_feeds_exception(self, mock_create_feeds):
        """测试异常处理"""
        from backend.src.apps.backtest.infrastructure.data_feed import get_multi_data_feeds

        mock_create_feeds.side_effect = Exception("数据获取失败")

        with patch("backend.src.apps.backtest.infrastructure.data_feed.logger") as mock_logger:
            result = get_multi_data_feeds(["000001.SZ"], "2024-01-01", "2024-12-31")

            assert result == []
            mock_logger.error.assert_called_once()


class TestGetAvailableDataSource(unittest.TestCase):
    """测试 get_available_data_source 函数"""

    @patch("backend.src.apps.backtest.infrastructure.data_feed._DATA_FEEDS_AVAILABLE", True)
    @patch("backend.src.apps.backtest.infrastructure.data_feed.get_data_source_name")
    def test_get_available_data_source_success(self, mock_get_name):
        """测试成功获取数据源"""
        from backend.src.apps.backtest.infrastructure.data_feed import get_available_data_source

        mock_get_name.return_value = "tushare"

        result = get_available_data_source()

        assert result == "tushare"
        mock_get_name.assert_called_once()

    @patch("backend.src.apps.backtest.infrastructure.data_feed.get_data_source_name")
    def test_get_available_data_source_module_unavailable(self, mock_get_name):
        """测试模块不可用时返回 mock"""
        from backend.src.apps.backtest.infrastructure.data_feed import get_available_data_source

        mock_get_name.return_value = "mock"

        result = get_available_data_source()
        assert result == "mock"


class TestBacktestDataProvider(unittest.TestCase):
    """测试 BacktestDataProvider 类"""

    def test_init_default(self):
        """测试默认初始化"""
        from backend.src.apps.backtest.infrastructure.data_feed import BacktestDataProvider

        provider = BacktestDataProvider()
        assert provider.default_period == "1d"
        assert provider.default_data_source is None

    def test_init_custom(self):
        """测试自定义参数初始化"""
        from backend.src.apps.backtest.infrastructure.data_feed import BacktestDataProvider

        provider = BacktestDataProvider(default_period="1h", default_data_source="tushare")
        assert provider.default_period == "1h"
        assert provider.default_data_source == "tushare"

    @patch("backend.src.apps.backtest.infrastructure.data_feed._DATA_FEEDS_AVAILABLE", True)
    @patch("backend.src.apps.backtest.infrastructure.data_feed.create_data_feed")
    def test_get_feed(self, mock_create_feed):
        """测试 get_feed 方法"""
        from backend.src.apps.backtest.infrastructure.data_feed import BacktestDataProvider

        mock_feed = MagicMock()
        mock_create_feed.return_value = mock_feed

        provider = BacktestDataProvider(default_period="1d")
        result = provider.get_feed("000001.SZ", "2024-01-01", "2024-12-31")

        assert result is mock_feed
        mock_create_feed.assert_called_once()
        call_kwargs = mock_create_feed.call_args.kwargs
        assert call_kwargs["symbol"] == "000001.SZ"
        assert call_kwargs["period"] == "1d"


if __name__ == "__main__":
    unittest.main()
