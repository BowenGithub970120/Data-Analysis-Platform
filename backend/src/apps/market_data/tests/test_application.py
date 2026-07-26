"""market_data 应用层单元测试。

测试 application/command_handlers.py 和 application/query_handlers.py。
所有测试均使用 MagicMock 仓储，不依赖真实数据库或网络。
"""

from __future__ import annotations

from datetime import date
from unittest.mock import MagicMock, call

import pytest

from backend.src.apps.market_data.application.command_handlers import MarketDataCommandHandler
from backend.src.apps.market_data.application.commands import (
    BatchSaveMarketDataCommand,
    SaveMarketDataCommand,
    SaveSymbolCommand,
)
from backend.src.apps.market_data.application.query_handlers import MarketDataQueryHandler
from backend.src.apps.market_data.application.queries import (
    GetLatestPriceQuery,
    GetMarketDataQuery,
    GetSymbolQuery,
    ListMarketDataQuery,
    ListSymbolsQuery,
)
from backend.src.apps.market_data.domain.entities import (
    AssetType,
    DataSource,
    MarketData,
    Symbol,
)
from backend.src.apps.market_data.domain.services import MarketDataService

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 命令对象测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestSaveMarketDataCommand:
    """SaveMarketDataCommand 测试。"""

    def test_create(self) -> None:
        """创建保存市场数据命令。"""
        cmd = SaveMarketDataCommand(
            symbol="000001.SZ",
            asset_type="stock",
            trade_date=date(2026, 1, 15),
            open=10.0,
            high=11.0,
            low=9.5,
            close=10.5,
            volume=1000000,
            amount=10500000,
            data_source="tushare",
        )
        assert cmd.symbol == "000001.SZ"
        assert cmd.asset_type == "stock"
        assert cmd.trade_date == date(2026, 1, 15)
        assert cmd.open == 10.0
        assert cmd.high == 11.0
        assert cmd.low == 9.5
        assert cmd.close == 10.5
        assert cmd.volume == 1000000
        assert cmd.amount == 10500000
        assert cmd.data_source == "tushare"


class TestSaveSymbolCommand:
    """SaveSymbolCommand 测试。"""

    def test_create_with_defaults(self) -> None:
        """创建保存标的命令（使用默认值）。"""
        cmd = SaveSymbolCommand(
            symbol="000001.SZ",
            name="平安银行",
            asset_type="stock",
            exchange="SZ",
        )
        assert cmd.symbol == "000001.SZ"
        assert cmd.name == "平安银行"
        assert cmd.asset_type == "stock"
        assert cmd.exchange == "SZ"
        assert cmd.list_date is None
        assert cmd.delist_date is None

    def test_create_with_dates(self) -> None:
        """创建带上市/退市日期的命令。"""
        cmd = SaveSymbolCommand(
            symbol="000001.SZ",
            name="平安银行",
            asset_type="stock",
            exchange="SZ",
            list_date=date(1991, 4, 3),
            delist_date=None,
        )
        assert cmd.list_date == date(1991, 4, 3)
        assert cmd.delist_date is None


class TestBatchSaveMarketDataCommand:
    """BatchSaveMarketDataCommand 测试。"""

    def test_create_empty(self) -> None:
        """创建空批量命令。"""
        cmd = BatchSaveMarketDataCommand(data_list=[])
        assert cmd.data_list == []

    def test_create_with_data(self) -> None:
        """创建带数据的批量命令。"""
        items = [
            SaveMarketDataCommand(
                symbol="000001.SZ",
                asset_type="stock",
                trade_date=date(2026, 1, 15),
                open=10.0,
                high=11.0,
                low=9.5,
                close=10.5,
                volume=1000000,
                amount=10500000,
                data_source="tushare",
            ),
            SaveMarketDataCommand(
                symbol="600036.SH",
                asset_type="stock",
                trade_date=date(2026, 1, 15),
                open=35.0,
                high=36.0,
                low=34.5,
                close=35.5,
                volume=2000000,
                amount=71000000,
                data_source="tushare",
            ),
        ]
        cmd = BatchSaveMarketDataCommand(data_list=items)
        assert len(cmd.data_list) == 2
        assert cmd.data_list[0].symbol == "000001.SZ"
        assert cmd.data_list[1].symbol == "600036.SH"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 查询对象测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestGetMarketDataQuery:
    """GetMarketDataQuery 测试。"""

    def test_create(self) -> None:
        """创建获取市场数据查询。"""
        q = GetMarketDataQuery(symbol="000001.SZ", trade_date=date(2026, 1, 15))
        assert q.symbol == "000001.SZ"
        assert q.trade_date == date(2026, 1, 15)


class TestGetLatestPriceQuery:
    """GetLatestPriceQuery 测试。"""

    def test_create(self) -> None:
        """创建获取最新价格查询。"""
        q = GetLatestPriceQuery(symbol="000001.SZ")
        assert q.symbol == "000001.SZ"


class TestListMarketDataQuery:
    """ListMarketDataQuery 测试。"""

    def test_create_with_defaults(self) -> None:
        """创建带默认 limit 的查询。"""
        q = ListMarketDataQuery(
            symbol="000001.SZ",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 1, 31),
        )
        assert q.symbol == "000001.SZ"
        assert q.start_date == date(2026, 1, 1)
        assert q.end_date == date(2026, 1, 31)
        assert q.limit == 1000

    def test_create_with_custom_limit(self) -> None:
        """创建自定义 limit 的查询。"""
        q = ListMarketDataQuery(
            symbol="000001.SZ",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 1, 31),
            limit=500,
        )
        assert q.limit == 500


class TestListSymbolsQuery:
    """ListSymbolsQuery 测试。"""

    def test_create_defaults(self) -> None:
        """创建默认查询。"""
        q = ListSymbolsQuery()
        assert q.asset_type is None
        assert q.is_active is None
        assert q.limit == 100

    def test_create_with_filters(self) -> None:
        """创建带过滤条件的查询。"""
        q = ListSymbolsQuery(asset_type="stock", is_active=True, limit=50)
        assert q.asset_type == "stock"
        assert q.is_active is True
        assert q.limit == 50


class TestGetSymbolQuery:
    """GetSymbolQuery 测试。"""

    def test_create(self) -> None:
        """创建获取标的查询。"""
        q = GetSymbolQuery(symbol="000001.SZ")
        assert q.symbol == "000001.SZ"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# MarketDataCommandHandler 测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestMarketDataCommandHandler:
    """MarketDataCommandHandler 测试。"""

    def test_handle_save_market_data_success(self) -> None:
        """保存市场数据命令成功。"""
        mock_data_repo = MagicMock()
        saved = MarketData(
            id=1,
            symbol="000001.SZ",
            asset_type=AssetType.STOCK,
            trade_date=date(2026, 1, 15),
            open=10.0,
            high=11.0,
            low=9.5,
            close=10.5,
            volume=1000000,
            amount=10500000,
            data_source=DataSource.TUSHARE,
        )
        mock_data_repo.save.return_value = saved

        handler = MarketDataCommandHandler(mock_data_repo, MagicMock())
        cmd = SaveMarketDataCommand(
            symbol="000001.SZ",
            asset_type="stock",
            trade_date=date(2026, 1, 15),
            open=10.0,
            high=11.0,
            low=9.5,
            close=10.5,
            volume=1000000,
            amount=10500000,
            data_source="tushare",
        )
        result = handler.handle_save_market_data(cmd)

        assert result.id == 1
        assert result.symbol == "000001.SZ"
        assert result.asset_type == AssetType.STOCK
        assert result.data_source == DataSource.TUSHARE
        assert result.close == 10.5
        mock_data_repo.save.assert_called_once()

    def test_handle_save_market_data_passes_correct_entity(self) -> None:
        """保存命令传入的实体字段正确。"""
        mock_data_repo = MagicMock()
        mock_data_repo.save.return_value = MarketData(id=1, symbol="000001.SZ")

        handler = MarketDataCommandHandler(mock_data_repo, MagicMock())
        cmd = SaveMarketDataCommand(
            symbol="600036.SH",
            asset_type="stock",
            trade_date=date(2026, 3, 1),
            open=35.0,
            high=36.0,
            low=34.5,
            close=35.5,
            volume=2000000,
            amount=71000000,
            data_source="akshare",
        )
        handler.handle_save_market_data(cmd)

        # 验证传给 repo.save 的实体字段
        saved_entity = mock_data_repo.save.call_args[0][0]
        assert saved_entity.symbol == "600036.SH"
        assert saved_entity.asset_type == AssetType.STOCK
        assert saved_entity.trade_date == date(2026, 3, 1)
        assert saved_entity.open == 35.0
        assert saved_entity.close == 35.5
        assert saved_entity.data_source == DataSource.AKSHARE

    def test_handle_save_symbol_success(self) -> None:
        """保存标的命令成功。"""
        mock_symbol_repo = MagicMock()
        saved = Symbol(
            symbol="000001.SZ",
            name="平安银行",
            asset_type=AssetType.STOCK,
            exchange="SZ",
            list_date=date(1991, 4, 3),
        )
        mock_symbol_repo.save.return_value = saved

        handler = MarketDataCommandHandler(MagicMock(), mock_symbol_repo)
        cmd = SaveSymbolCommand(
            symbol="000001.SZ",
            name="平安银行",
            asset_type="stock",
            exchange="SZ",
            list_date=date(1991, 4, 3),
        )
        result = handler.handle_save_symbol(cmd)

        assert result.symbol == "000001.SZ"
        assert result.name == "平安银行"
        assert result.exchange == "SZ"
        mock_symbol_repo.save.assert_called_once()

    def test_handle_save_symbol_passes_correct_entity(self) -> None:
        """保存标的命令传入的实体字段正确。"""
        mock_symbol_repo = MagicMock()
        mock_symbol_repo.save.return_value = Symbol(symbol="300750.SZ")

        handler = MarketDataCommandHandler(MagicMock(), mock_symbol_repo)
        cmd = SaveSymbolCommand(
            symbol="300750.SZ",
            name="宁德时代",
            asset_type="stock",
            exchange="SZ",
            list_date=date(2018, 6, 11),
        )
        handler.handle_save_symbol(cmd)

        saved_entity = mock_symbol_repo.save.call_args[0][0]
        assert saved_entity.symbol == "300750.SZ"
        assert saved_entity.name == "宁德时代"
        assert saved_entity.asset_type == AssetType.STOCK
        assert saved_entity.exchange == "SZ"
        assert saved_entity.list_date == date(2018, 6, 11)

    def test_handle_batch_save_market_data_success(self) -> None:
        """批量保存市场数据成功。"""
        mock_data_repo = MagicMock()

        def fake_save(data: MarketData) -> MarketData:
            data.id = hash(data.symbol) % 1000
            return data

        mock_data_repo.save.side_effect = fake_save

        handler = MarketDataCommandHandler(mock_data_repo, MagicMock())
        items = [
            SaveMarketDataCommand(
                symbol="000001.SZ",
                asset_type="stock",
                trade_date=date(2026, 1, 15),
                open=10.0,
                high=11.0,
                low=9.5,
                close=10.5,
                volume=1000000,
                amount=10500000,
                data_source="tushare",
            ),
            SaveMarketDataCommand(
                symbol="600036.SH",
                asset_type="stock",
                trade_date=date(2026, 1, 15),
                open=35.0,
                high=36.0,
                low=34.5,
                close=35.5,
                volume=2000000,
                amount=71000000,
                data_source="tushare",
            ),
        ]
        cmd = BatchSaveMarketDataCommand(data_list=items)
        results = handler.handle_batch_save_market_data(cmd)

        assert len(results) == 2
        assert results[0].symbol == "000001.SZ"
        assert results[1].symbol == "600036.SH"
        assert mock_data_repo.save.call_count == 2

    def test_handle_batch_save_market_data_empty(self) -> None:
        """批量保存空列表返回空列表。"""
        mock_data_repo = MagicMock()
        handler = MarketDataCommandHandler(mock_data_repo, MagicMock())
        cmd = BatchSaveMarketDataCommand(data_list=[])
        results = handler.handle_batch_save_market_data(cmd)

        assert results == []
        mock_data_repo.save.assert_not_called()

    def test_handle_batch_save_market_data_single(self) -> None:
        """批量保存单条数据。"""
        mock_data_repo = MagicMock()
        mock_data_repo.save.return_value = MarketData(id=1, symbol="000001.SZ")

        handler = MarketDataCommandHandler(mock_data_repo, MagicMock())
        items = [
            SaveMarketDataCommand(
                symbol="000001.SZ",
                asset_type="stock",
                trade_date=date(2026, 1, 15),
                open=10.0,
                high=11.0,
                low=9.5,
                close=10.5,
                volume=1000000,
                amount=10500000,
                data_source="tushare",
            ),
        ]
        cmd = BatchSaveMarketDataCommand(data_list=items)
        results = handler.handle_batch_save_market_data(cmd)

        assert len(results) == 1
        mock_data_repo.save.assert_called_once()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# MarketDataQueryHandler 测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestMarketDataQueryHandler:
    """MarketDataQueryHandler 测试。"""

    def _make_handler(self) -> tuple[MarketDataQueryHandler, MagicMock, MagicMock, MagicMock]:
        """创建带 mock 依赖的 handler。"""
        mock_data_repo = MagicMock()
        mock_symbol_repo = MagicMock()
        mock_service = MagicMock(spec=MarketDataService)
        handler = MarketDataQueryHandler(mock_data_repo, mock_symbol_repo, mock_service)
        return handler, mock_data_repo, mock_symbol_repo, mock_service

    def test_handle_get_market_data_found(self) -> None:
        """获取单条市场数据（存在）。"""
        handler, mock_data_repo, _, _ = self._make_handler()
        expected = MarketData(id=1, symbol="000001.SZ", close=10.5)
        mock_data_repo.get_by_symbol_date.return_value = expected

        query = GetMarketDataQuery(symbol="000001.SZ", trade_date=date(2026, 1, 15))
        result = handler.handle_get_market_data(query)

        assert result is not None
        assert result.id == 1
        assert result.symbol == "000001.SZ"
        mock_data_repo.get_by_symbol_date.assert_called_once_with("000001.SZ", date(2026, 1, 15))

    def test_handle_get_market_data_not_found(self) -> None:
        """获取单条市场数据（不存在）。"""
        handler, mock_data_repo, _, _ = self._make_handler()
        mock_data_repo.get_by_symbol_date.return_value = None

        query = GetMarketDataQuery(symbol="999999.SZ", trade_date=date(2026, 1, 15))
        result = handler.handle_get_market_data(query)

        assert result is None
        mock_data_repo.get_by_symbol_date.assert_called_once()

    def test_handle_get_latest_price_found(self) -> None:
        """获取最新价格（存在）。"""
        handler, _, _, mock_service = self._make_handler()
        mock_service.get_latest_price.return_value = 15.5

        query = GetLatestPriceQuery(symbol="000001.SZ")
        result = handler.handle_get_latest_price(query)

        assert result == 15.5
        mock_service.get_latest_price.assert_called_once_with("000001.SZ")

    def test_handle_get_latest_price_not_found(self) -> None:
        """获取最新价格（不存在）。"""
        handler, _, _, mock_service = self._make_handler()
        mock_service.get_latest_price.return_value = None

        query = GetLatestPriceQuery(symbol="999999.SZ")
        result = handler.handle_get_latest_price(query)

        assert result is None

    def test_handle_list_market_data(self) -> None:
        """获取市场数据列表。"""
        handler, mock_data_repo, _, _ = self._make_handler()
        expected = [
            MarketData(id=1, symbol="000001.SZ", close=10.0),
            MarketData(id=2, symbol="000001.SZ", close=11.0),
        ]
        mock_data_repo.list_by_symbol.return_value = expected

        query = ListMarketDataQuery(
            symbol="000001.SZ",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 1, 31),
            limit=500,
        )
        result = handler.handle_list_market_data(query)

        assert len(result) == 2
        assert result[0].close == 10.0
        assert result[1].close == 11.0
        mock_data_repo.list_by_symbol.assert_called_once_with(
            "000001.SZ",
            date(2026, 1, 1),
            date(2026, 1, 31),
            500,
        )

    def test_handle_list_market_data_empty(self) -> None:
        """获取市场数据列表（空）。"""
        handler, mock_data_repo, _, _ = self._make_handler()
        mock_data_repo.list_by_symbol.return_value = []

        query = ListMarketDataQuery(
            symbol="000001.SZ",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 1, 31),
        )
        result = handler.handle_list_market_data(query)

        assert result == []

    def test_handle_list_market_data_default_limit(self) -> None:
        """获取市场数据列表使用默认 limit。"""
        handler, mock_data_repo, _, _ = self._make_handler()
        mock_data_repo.list_by_symbol.return_value = []

        query = ListMarketDataQuery(
            symbol="000001.SZ",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 1, 31),
        )
        handler.handle_list_market_data(query)

        # 验证默认 limit=1000 被传递
        mock_data_repo.list_by_symbol.assert_called_once_with(
            "000001.SZ",
            date(2026, 1, 1),
            date(2026, 1, 31),
            1000,
        )

    def test_handle_list_symbols_no_filter(self) -> None:
        """获取标的列表（无过滤）。"""
        handler, _, mock_symbol_repo, _ = self._make_handler()
        expected = [
            Symbol(symbol="000001.SZ", name="平安银行"),
            Symbol(symbol="600036.SH", name="招商银行"),
        ]
        mock_symbol_repo.list_all.return_value = expected

        query = ListSymbolsQuery()
        result = handler.handle_list_symbols(query)

        assert len(result) == 2
        mock_symbol_repo.list_all.assert_called_once_with(
            asset_type=None,
            is_active=None,
            limit=100,
        )

    def test_handle_list_symbols_with_filters(self) -> None:
        """获取标的列表（带过滤）。"""
        handler, _, mock_symbol_repo, _ = self._make_handler()
        expected = [Symbol(symbol="000001.SZ", name="平安银行")]
        mock_symbol_repo.list_all.return_value = expected

        query = ListSymbolsQuery(asset_type="stock", is_active=True, limit=50)
        result = handler.handle_list_symbols(query)

        assert len(result) == 1
        mock_symbol_repo.list_all.assert_called_once_with(
            asset_type="stock",
            is_active=True,
            limit=50,
        )

    def test_handle_list_symbols_empty(self) -> None:
        """获取标的列表（空）。"""
        handler, _, mock_symbol_repo, _ = self._make_handler()
        mock_symbol_repo.list_all.return_value = []

        query = ListSymbolsQuery()
        result = handler.handle_list_symbols(query)

        assert result == []

    def test_handle_get_symbol_found(self) -> None:
        """获取单个标的（存在）。"""
        handler, _, mock_symbol_repo, _ = self._make_handler()
        expected = Symbol(symbol="000001.SZ", name="平安银行", exchange="SZ")
        mock_symbol_repo.get_by_symbol.return_value = expected

        query = GetSymbolQuery(symbol="000001.SZ")
        result = handler.handle_get_symbol(query)

        assert result is not None
        assert result.symbol == "000001.SZ"
        assert result.name == "平安银行"
        mock_symbol_repo.get_by_symbol.assert_called_once_with("000001.SZ")

    def test_handle_get_symbol_not_found(self) -> None:
        """获取单个标的（不存在）。"""
        handler, _, mock_symbol_repo, _ = self._make_handler()
        mock_symbol_repo.get_by_symbol.return_value = None

        query = GetSymbolQuery(symbol="999999.SZ")
        result = handler.handle_get_symbol(query)

        assert result is None
        mock_symbol_repo.get_by_symbol.assert_called_once_with("999999.SZ")
