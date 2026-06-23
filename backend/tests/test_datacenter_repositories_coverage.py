"""
Datacenter Repositories 覆盖率测试
=================================
覆盖模块：backend/src/apps/datacenter/infrastructure/repositories.py
目标覆盖率：80%

测试策略：
- Mock SQLAlchemy Session
- 测试市场数据、股票信息等仓库操作
"""

from datetime import date, datetime
from unittest.mock import MagicMock

import pytest


@pytest.mark.skip(
    reason="StockRepository/MarketDataRepository/SectorRepository/IndexRepository 已从 infrastructure.repositories 中移除，改用 SQLiteDataSourceRepository 等"
)
class TestStockRepository:
    """股票仓库测试"""

    @pytest.fixture
    def mock_session(self):
        """Mock 数据库会话"""
        session = MagicMock()
        return session

    def test_find_by_symbol(self, mock_session):
        """测试按代码查找股票"""
        from backend.src.apps.datacenter.infrastructure.repositories import StockRepository

        mock_stock = MagicMock()
        mock_stock.id = "stock_1"
        mock_stock.symbol = "000001.SZ"
        mock_stock.name = "平安银行"

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_stock
        mock_session.execute.return_value = mock_result

        repo = StockRepository(mock_session)
        result = repo.find_by_symbol("000001.SZ")

        assert result is not None
        assert result.symbol == "000001.SZ"

    def test_find_by_symbol_not_found(self, mock_session):
        """测试查找不存在的股票"""
        from backend.src.apps.datacenter.infrastructure.repositories import StockRepository

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_session.execute.return_value = mock_result

        repo = StockRepository(mock_session)
        result = repo.find_by_symbol("INVALID.SZ")

        assert result is None

    def test_save_stock(self, mock_session):
        """测试保存股票"""
        from backend.src.apps.datacenter.infrastructure.repositories import StockRepository

        new_stock = MagicMock()
        new_stock.symbol = "000002.SZ"
        new_stock.name = "万科A"

        repo = StockRepository(mock_session)
        result = repo.save(new_stock)

        assert result is not None
        mock_session.add.assert_called()
        mock_session.commit.assert_called()

    def test_find_all_active(self, mock_session):
        """测试查找所有活跃股票"""
        from backend.src.apps.datacenter.infrastructure.repositories import StockRepository

        mock_stocks = [MagicMock(id="stock_1", symbol="000001.SZ"), MagicMock(id="stock_2", symbol="000002.SZ")]

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = mock_stocks
        mock_session.execute.return_value = mock_result

        repo = StockRepository(mock_session)
        result = repo.find_all_active()

        assert len(result) == 2


@pytest.mark.skip(reason="类已从 infrastructure.repositories 中移除")
class TestMarketDataRepository:
    """市场数据仓库测试"""

    @pytest.fixture
    def mock_session(self):
        """Mock 数据库会话"""
        session = MagicMock()
        return session

    def test_save_daily_bar(self, mock_session):
        """测试保存日 K 线"""
        from backend.src.apps.datacenter.infrastructure.repositories import MarketDataRepository

        daily_bar = MagicMock()
        daily_bar.symbol = "000001.SZ"
        daily_bar.date = date(2024, 1, 1)

        repo = MarketDataRepository(mock_session)
        result = repo.save_daily_bar(daily_bar)

        assert result is not None
        mock_session.add.assert_called()

    def test_find_daily_bars_by_date_range(self, mock_session):
        """测试按日期范围查找日 K 线"""
        from backend.src.apps.datacenter.infrastructure.repositories import MarketDataRepository

        mock_bars = [
            MagicMock(symbol="000001.SZ", date=date(2024, 1, 1)),
            MagicMock(symbol="000001.SZ", date=date(2024, 1, 2)),
        ]

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = mock_bars
        mock_session.execute.return_value = mock_result

        repo = MarketDataRepository(mock_session)
        result = repo.find_daily_bars("000001.SZ", start_date=date(2024, 1, 1), end_date=date(2024, 1, 31))

        assert len(result) == 2

    def test_find_minute_bars(self, mock_session):
        """测试查找分钟 K 线"""
        from backend.src.apps.datacenter.infrastructure.repositories import MarketDataRepository

        mock_bars = [MagicMock(symbol="000001.SZ", datetime=datetime(2024, 1, 1, 9, 30))]

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = mock_bars
        mock_session.execute.return_value = mock_result

        repo = MarketDataRepository(mock_session)
        result = repo.find_minute_bars("000001.SZ", period="5m")

        assert isinstance(result, list)

    def test_find_latest_price(self, mock_session):
        """测试查找最新价格"""
        from backend.src.apps.datacenter.infrastructure.repositories import MarketDataRepository

        mock_price = MagicMock()
        mock_price.close = 10.5

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_price
        mock_session.execute.return_value = mock_result

        repo = MarketDataRepository(mock_session)
        result = repo.find_latest_price("000001.SZ")

        assert result is not None


@pytest.mark.skip(reason="类已从 infrastructure.repositories 中移除")
class TestSectorRepository:
    """板块仓库测试"""

    @pytest.fixture
    def mock_session(self):
        """Mock 数据库会话"""
        session = MagicMock()
        return session

    def test_find_by_name(self, mock_session):
        """测试按名称查找板块"""
        from backend.src.apps.datacenter.infrastructure.repositories import SectorRepository

        mock_sector = MagicMock()
        mock_sector.id = "sector_1"
        mock_sector.name = "沪深300"

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_sector
        mock_session.execute.return_value = mock_result

        repo = SectorRepository(mock_session)
        result = repo.find_by_name("沪深300")

        assert result is not None
        assert result.name == "沪深300"

    def test_find_stocks_in_sector(self, mock_session):
        """测试查找板块内的股票"""
        from backend.src.apps.datacenter.infrastructure.repositories import SectorRepository

        mock_stocks = [MagicMock(symbol="000001.SZ"), MagicMock(symbol="000002.SZ")]

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = mock_stocks
        mock_session.execute.return_value = mock_result

        repo = SectorRepository(mock_session)
        result = repo.find_stocks_in_sector("sector_1")

        assert len(result) == 2


@pytest.mark.skip(reason="类已从 infrastructure.repositories 中移除")
class TestIndexRepository:
    """指数仓库测试"""

    @pytest.fixture
    def mock_session(self):
        """Mock 数据库会话"""
        session = MagicMock()
        return session

    def test_find_index_by_code(self, mock_session):
        """测试按代码查找指数"""
        from backend.src.apps.datacenter.infrastructure.repositories import IndexRepository

        mock_index = MagicMock()
        mock_index.id = "index_1"
        mock_index.code = "000001.SH"
        mock_index.name = "上证指数"

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_index
        mock_session.execute.return_value = mock_result

        repo = IndexRepository(mock_session)
        result = repo.find_by_code("000001.SH")

        assert result is not None
        assert result.code == "000001.SH"

    def test_save_index(self, mock_session):
        """测试保存指数"""
        from backend.src.apps.datacenter.infrastructure.repositories import IndexRepository

        new_index = MagicMock()
        new_index.code = "399001.SZ"
        new_index.name = "深证成指"

        repo = IndexRepository(mock_session)
        result = repo.save(new_index)

        assert result is not None
        mock_session.add.assert_called()


@pytest.mark.skip(reason="类已从 infrastructure.repositories 中移除")
class TestEdgeCases:
    """边界条件测试"""

    def test_find_by_empty_symbol(self):
        """测试按空代码查找"""
        from backend.src.apps.datacenter.infrastructure.repositories import StockRepository

        session = MagicMock()
        repo = StockRepository(session)
        result = repo.find_by_symbol("")

        assert result is None

    def test_find_daily_bars_empty_result(self):
        """测试查找空结果"""
        from backend.src.apps.datacenter.infrastructure.repositories import MarketDataRepository

        session = MagicMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        session.execute.return_value = mock_result

        repo = MarketDataRepository(session)
        result = repo.find_daily_bars("INVALID.SZ")

        assert result == []

    def test_save_with_exception(self):
        """测试保存时异常"""
        from backend.src.apps.datacenter.infrastructure.repositories import StockRepository

        session = MagicMock()
        session.add.side_effect = Exception("Database error")

        repo = StockRepository(session)

        with pytest.raises(Exception):
            repo.save(MagicMock())
