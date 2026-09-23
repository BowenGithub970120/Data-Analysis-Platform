"""回测交易上下文 - 数据馈送适配器

封装 backend.src.apps.backtrader_engine.data_feeds 的功能，提供统一的数据接口。
"""

import logging
from typing import Any

logger = logging.getLogger(__name__)

# 尝试导入 backtrader_engine 的数据馈送模块
_DATA_FEEDS_AVAILABLE = False
_create_data_feed = None
_create_multi_symbol_mock_feeds = None

try:
    from backend.src.apps.backtrader_engine.data_feeds import (
        create_data_feed as _create_data_feed,
    )
    from backend.src.apps.backtrader_engine.data_feeds import (
        create_multi_symbol_mock_feeds as _create_multi_mock,
    )
    from backend.src.apps.backtrader_engine.data_feeds import (
        get_data_source_name,
    )

    _DATA_FEEDS_AVAILABLE = True
    create_data_feed = _create_data_feed
    create_multi_symbol_mock_feeds = _create_multi_mock
    logger.info(f"[Backtest DataFeed] 数据馈送模块已加载，数据源: {get_data_source_name()}")
except ImportError as e:
    logger.warning(f"[Backtest DataFeed] 无法导入 backend.src.apps.backtrader_engine.data_feeds: {e}")

    def get_data_source_name() -> str:
        return "mock"


def get_data_feed(
    symbol: str,
    start_date: str,
    end_date: str,
    period: str = "1d",
    data_source: str | None = None,
    asset_type: str | None = None,
) -> Any:
    """
    获取单个标的的数据源

    Args:
        symbol: 股票/期货代码
        start_date: 开始日期 "YYYY-MM-DD"
        end_date: 结束日期 "YYYY-MM-DD"
        period: K线周期
        data_source: 数据源偏好
        asset_type: 资产类型

    Returns:
        bt.feeds.PandasData 或 None
    """
    if not _DATA_FEEDS_AVAILABLE:
        logger.error("[Backtest DataFeed] 数据馈送模块不可用")
        return None

    try:
        # 计算日期范围内的K线数量
        from datetime import datetime

        start = datetime.strptime(start_date, "%Y-%m-%d")
        end = datetime.strptime(end_date, "%Y-%m-%d")
        days = (end - start).days
        count = days  # 粗略估计

        feed = create_data_feed(
            symbol=symbol,
            period=period,
            count=count,
            start_date=start_date,
            end_date=end_date,
            data_source=data_source,
            asset_type=asset_type,
        )
        return feed
    except Exception as e:
        logger.error(f"[Backtest DataFeed] 获取数据源失败 [{symbol}]: {e}")
        return None


def get_multi_data_feeds(
    symbols: list[str],
    start_date: str,
    end_date: str,
    period: str = "1d",
) -> list[tuple[str, Any]]:
    """
    获取多个标的的数据源

    Args:
        symbols: 股票代码列表
        start_date: 开始日期
        end_date: 结束日期
        period: K线周期

    Returns:
        List[Tuple[str, bt.feeds.PandasData]]
    """
    if not _DATA_FEEDS_AVAILABLE:
        logger.error("[Backtest DataFeed] 数据馈送模块不可用")
        return []

    try:
        feeds = create_multi_symbol_mock_feeds(
            symbols=symbols,
            start_date=start_date,
            end_date=end_date,
        )
        return feeds
    except Exception as e:
        logger.error(f"[Backtest DataFeed] 获取多标的数据源失败: {e}")
        return []


def get_available_data_source() -> str:
    """获取当前可用的数据源名称"""
    return get_data_source_name()


class BacktestDataProvider:
    """
    回测数据提供者（领域服务使用）

    封装数据获取逻辑，提供统一接口给回测引擎使用。
    """

    def __init__(
        self,
        default_period: str = "1d",
        default_data_source: str | None = None,
    ):
        self.default_period = default_period
        self.default_data_source = default_data_source

    def get_feed(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
        asset_type: str | None = None,
    ) -> Any:
        """
        获取数据源

        Args:
            symbol: 标的代码
            start_date: 开始日期
            end_date: 结束日期
            asset_type: 资产类型（stock/futures/options）

        Returns:
            Backtrader 数据源
        """
        return get_data_feed(
            symbol=symbol,
            start_date=start_date,
            end_date=end_date,
            period=self.default_period,
            data_source=self.default_data_source,
            asset_type=asset_type,
        )

    def get_multi_feeds(
        self,
        symbols: list[str],
        start_date: str,
        end_date: str,
    ) -> list[tuple[str, Any]]:
        """
        获取多个标的的数据源

        Args:
            symbols: 标的代码列表
            start_date: 开始日期
            end_date: 结束日期

        Returns:
            List[(标的代码, 数据源)]
        """
        return get_multi_data_feeds(
            symbols=symbols,
            start_date=start_date,
            end_date=end_date,
            period=self.default_period,
        )
