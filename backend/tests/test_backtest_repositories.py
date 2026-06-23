"""测试回测仓储层 - SQLAlchemy Repository

覆盖 backtest/infrastructure/repositories.py 的所有方法。
使用 Mock 隔离数据库依赖。
"""

import os
import sys
from datetime import date, datetime
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from backend.src.apps.backtest.domain.entities import Backtest, BacktestStatus
from backend.src.apps.backtest.infrastructure.repositories import (
    SQLAlchemyBacktestRepository,
    _parse_date,
    _status_to_enum,
    _to_entity,
    _to_model,
)


class TestHelperFunctions:
    """测试辅助函数"""

    def test_status_to_enum_valid(self):
        """测试有效状态转换"""
        assert _status_to_enum("pending") == BacktestStatus.PENDING
        assert _status_to_enum("running") == BacktestStatus.RUNNING
        assert _status_to_enum("completed") == BacktestStatus.COMPLETED
        assert _status_to_enum("failed") == BacktestStatus.FAILED
        assert _status_to_enum("cancelled") == BacktestStatus.CANCELLED

    def test_status_to_enum_invalid(self):
        """测试无效状态返回默认值"""
        result = _status_to_enum("invalid_status")
        assert result == BacktestStatus.PENDING

    def test_parse_date_valid(self):
        """测试有效日期解析"""
        result = _parse_date("2024-01-15")
        assert result == date(2024, 1, 15)

    def test_parse_date_invalid(self):
        """测试无效日期返回今天"""
        result = _parse_date("invalid")
        assert result == date.today()

    def test_parse_date_none(self):
        """测试 None 日期返回今天"""
        result = _parse_date(None)
        assert result == date.today()


class TestSQLAlchemyBacktestRepository:
    """测试 SQLAlchemyBacktestRepository 类"""

    @pytest.fixture
    def mock_db_session(self):
        """创建 Mock 数据库会话"""
        return MagicMock()

    @pytest.fixture
    def mock_model(self):
        """创建 Mock 数据库模型"""
        model = MagicMock()
        model.id = 1
        model.strategy_id = "1"
        model.name = "测试回测"
        model.start_date = "2024-01-01"
        model.end_date = "2024-12-31"
        model.initial_capital = 1000000.0
        model.commission = 0.0003
        model.status = "pending"
        model.final_value = 0.0
        model.total_return = 0.0
        model.annual_return = 0.0
        model.sharpe_ratio = 0.0
        model.max_drawdown = 0.0
        model.max_drawdown_duration = 0
        model.win_rate = 0.0
        model.profit_loss_ratio = 0.0
        model.total_trades = 0
        model.created_at = "2024-01-01 10:00:00"
        return model

    def test_init_with_db(self, mock_db_session):
        """测试初始化（传入 db）"""
        repo = SQLAlchemyBacktestRepository(db=mock_db_session)
        assert repo._db == mock_db_session

    def test_init_without_db(self):
        """测试初始化（不传入 db）"""
        with patch("backend.src.apps.backtest.infrastructure.repositories.get_db"):
            repo = SQLAlchemyBacktestRepository()
            assert repo._db is None

    def test_save_new_backtest(self, mock_db_session):
        """测试保存新回测"""
        mock_query = MagicMock()
        mock_query.filter.return_value.first.return_value = None
        mock_db_session.query.return_value = mock_query

        repo = SQLAlchemyBacktestRepository(db=mock_db_session)
        backtest = Backtest(
            strategy_id=1,
            name="新回测",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
        )

        with patch(
            "backend.src.apps.backtest.infrastructure.repositories._to_model", return_value=MagicMock()
        ) as mock_to_model:
            mock_model = MagicMock()
            mock_model.id = 1
            mock_to_model.return_value = mock_model
            mock_db_session.add = MagicMock()
            mock_db_session.commit = MagicMock()
            mock_db_session.refresh = MagicMock()

            result = repo.save(backtest)
            _ = result  # used for future assertion

            assert backtest.id == 1

    def test_save_existing_backtest(self, mock_db_session, mock_model):
        """测试保存已存在的回测"""
        mock_query = MagicMock()
        mock_query.filter.return_value.first.return_value = mock_model
        mock_db_session.query.return_value = mock_query

        repo = SQLAlchemyBacktestRepository(db=mock_db_session)
        backtest = Backtest(
            id=1,
            strategy_id=1,
            name="更新后的回测",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
        )

        result = repo.save(backtest)

        assert result == backtest
        assert mock_model.name == "更新后的回测"

    def test_get_by_id_found(self, mock_db_session, mock_model):
        """测试通过 ID 获取回测（存在）"""
        mock_query = MagicMock()
        mock_query.filter.return_value.first.return_value = mock_model
        mock_db_session.query.return_value = mock_query

        repo = SQLAlchemyBacktestRepository(db=mock_db_session)
        result = repo.get_by_id(1)

        assert result is not None
        assert result.id == 1
        assert result.name == "测试回测"

    def test_get_by_id_not_found(self, mock_db_session):
        """测试通过 ID 获取回测（不存在）"""
        mock_query = MagicMock()
        mock_query.filter.return_value.first.return_value = None
        mock_db_session.query.return_value = mock_query

        repo = SQLAlchemyBacktestRepository(db=mock_db_session)
        result = repo.get_by_id(999)

        assert result is None

    def test_list_no_filters(self, mock_db_session, mock_model):
        """测试列表查询（无过滤）"""
        mock_query = MagicMock()
        mock_query.count.return_value = 1
        mock_offset = MagicMock()
        mock_offset.offset.return_value.limit.return_value.all.return_value = [mock_model]
        mock_query.order_by.return_value = mock_offset
        mock_db_session.query.return_value = mock_query

        repo = SQLAlchemyBacktestRepository(db=mock_db_session)
        items, total = repo.list(page=1, page_size=20)

        assert len(items) == 1
        assert total == 1

    def test_list_with_strategy_filter(self, mock_db_session, mock_model):
        """测试列表查询（按策略过滤）"""
        mock_query = MagicMock()
        mock_query.count.return_value = 1
        # 模拟链式调用
        mock_query.filter.return_value = mock_query
        mock_query.order_by.return_value = mock_query
        mock_query.offset.return_value.limit.return_value.all.return_value = [mock_model]
        mock_db_session.query.return_value = mock_query

        repo = SQLAlchemyBacktestRepository(db=mock_db_session)
        items, total = repo.list(page=1, page_size=20, strategy_id=1)

        assert total == 1
        mock_query.filter.assert_called()

    def test_list_with_status_filter(self, mock_db_session, mock_model):
        """测试列表查询（按状态过滤）"""
        mock_query = MagicMock()
        mock_query.count.return_value = 1
        # 模拟链式调用
        mock_query.filter.return_value = mock_query
        mock_query.order_by.return_value = mock_query
        mock_query.offset.return_value.limit.return_value.all.return_value = [mock_model]
        mock_db_session.query.return_value = mock_query

        repo = SQLAlchemyBacktestRepository(db=mock_db_session)
        items, total = repo.list(page=1, page_size=20, status=BacktestStatus.PENDING)

        assert total == 1
        mock_query.filter.assert_called()

    def test_delete_found(self, mock_db_session, mock_model):
        """测试删除回测（存在）"""
        mock_query = MagicMock()
        mock_query.filter.return_value.first.return_value = mock_model
        mock_db_session.query.return_value = mock_query
        mock_db_session.delete = MagicMock()
        mock_db_session.commit = MagicMock()

        repo = SQLAlchemyBacktestRepository(db=mock_db_session)
        result = repo.delete(1)

        assert result is True
        mock_db_session.delete.assert_called_once()

    def test_delete_not_found(self, mock_db_session):
        """测试删除回测（不存在）"""
        mock_query = MagicMock()
        mock_query.filter.return_value.first.return_value = None
        mock_db_session.query.return_value = mock_query

        repo = SQLAlchemyBacktestRepository(db=mock_db_session)
        result = repo.delete(999)

        assert result is False

    def test_update_status_found(self, mock_db_session, mock_model):
        """测试更新状态（存在）"""
        mock_query = MagicMock()
        mock_query.filter.return_value.first.return_value = mock_model
        mock_db_session.query.return_value = mock_query
        mock_db_session.commit = MagicMock()

        repo = SQLAlchemyBacktestRepository(db=mock_db_session)
        result = repo.update_status(1, BacktestStatus.COMPLETED)

        assert result is True
        assert mock_model.status == "completed"

    def test_update_status_not_found(self, mock_db_session):
        """测试更新状态（不存在）"""
        mock_query = MagicMock()
        mock_query.filter.return_value.first.return_value = None
        mock_db_session.query.return_value = mock_query

        repo = SQLAlchemyBacktestRepository(db=mock_db_session)
        result = repo.update_status(999, BacktestStatus.COMPLETED)

        assert result is False


class TestToModel:
    """测试 _to_model 函数"""

    def test_to_model_basic(self):
        """测试基本转换"""
        backtest = Backtest(
            id=1,
            strategy_id=1,
            name="测试",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
            initial_capital=1000000.0,
            commission=0.0003,
            status=BacktestStatus.PENDING,
            created_at=datetime(2024, 1, 1, 10, 0, 0),
        )

        model = _to_model(backtest)

        assert model.id == 1
        assert model.strategy_id == "1"
        assert model.name == "测试"
        assert model.status == "pending"

    def test_to_model_with_result(self):
        """测试带结果的转换"""
        backtest = Backtest(
            id=1,
            strategy_id=1,
            name="已完成回测",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
            initial_capital=1000000.0,
            commission=0.0003,
            status=BacktestStatus.COMPLETED,
            final_value=1100000.0,
            total_return=0.1,
            annual_return=0.1,
            sharpe_ratio=1.5,
            max_drawdown=0.05,
            win_rate=0.6,
            total_trades=100,
            created_at=datetime(2024, 1, 1, 10, 0, 0),
        )

        model = _to_model(backtest)

        assert model.final_value == 1100000.0
        assert model.total_return == 0.1
        assert model.sharpe_ratio == 1.5


class TestToEntity:
    """测试 _to_entity 函数"""

    def test_to_entity_basic(self):
        """测试基本转换"""
        model = MagicMock()
        model.id = 1
        model.strategy_id = "1"
        model.name = "测试"
        model.start_date = "2024-01-01"
        model.end_date = "2024-12-31"
        model.initial_capital = 1000000.0
        model.commission = 0.0003
        model.status = "pending"
        model.final_value = 0.0
        model.total_return = 0.0
        model.annual_return = 0.0
        model.sharpe_ratio = 0.0
        model.max_drawdown = 0.0
        model.max_drawdown_duration = 0
        model.win_rate = 0.0
        model.profit_loss_ratio = 0.0
        model.total_trades = 0
        model.created_at = "2024-01-01 10:00:00"

        entity = _to_entity(model)

        assert entity.id == 1
        assert entity.strategy_id == 1
        assert entity.name == "测试"
        assert entity.status == BacktestStatus.PENDING

    def test_to_entity_non_digit_strategy_id(self):
        """测试非数字策略 ID 处理"""
        model = MagicMock()
        model.id = 1
        model.strategy_id = "abc"  # 非数字
        model.name = "测试"
        model.start_date = "2024-01-01"
        model.end_date = "2024-12-31"
        model.initial_capital = 1000000.0
        model.commission = 0.0003
        model.status = "pending"
        model.final_value = 0.0
        model.total_return = 0.0
        model.annual_return = 0.0
        model.sharpe_ratio = 0.0
        model.max_drawdown = 0.0
        model.max_drawdown_duration = 0
        model.win_rate = 0.0
        model.profit_loss_ratio = 0.0
        model.total_trades = 0
        model.created_at = "2024-01-01 10:00:00"

        entity = _to_entity(model)

        # 非数字策略 ID 应该被转换为 0
        assert entity.strategy_id == 0
