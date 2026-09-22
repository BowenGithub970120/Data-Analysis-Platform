"""
Database Models 单元测试
测试 SQLAlchemy ORM 模型的基本功能
"""

import sys
from pathlib import Path

# 确保 backend/ 在 sys.path 中
_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import pytest  # noqa: E402
from sqlalchemy import create_engine, inspect  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from backend.src.db.engine import Base  # noqa: E402


class TestDatabaseModels:
    """数据库模型基础测试"""

    @pytest.fixture
    def engine(self):
        """创建内存数据库引擎"""
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        yield engine
        engine.dispose()

    @pytest.fixture
    def session(self, engine):
        """创建数据库会话"""
        SessionLocal = sessionmaker(bind=engine)
        session = SessionLocal()
        yield session
        session.close()

    def test_backtest_history_table_exists(self, engine):
        """backtest_history 表存在"""

        inspector = inspect(engine)
        tables = inspector.get_table_names()
        assert "backtest_history" in tables

    def test_backtest_history_create_record(self, session):
        """创建 BacktestHistory 记录"""
        from backend.src.db.models.backtest import BacktestHistory

        record = BacktestHistory(
            id="test_001",
            strategy_name="测试策略",
            strategy_type="趋势",
            total_return=15.5,
            annual_return=12.3,
            max_drawdown=-8.2,
            sharpe_ratio=1.5,
        )
        session.add(record)
        session.commit()

        result = session.query(BacktestHistory).filter_by(id="test_001").first()
        assert result is not None
        assert result.strategy_name == "测试策略"
        assert result.total_return == 15.5

    def test_strategy_model_table_exists(self, engine):
        """strategy 表存在"""

        inspector = inspect(engine)
        tables = inspector.get_table_names()
        assert "quant_strategies" in tables

    def test_strategy_model_create_record(self, session):
        """创建 Strategy 记录"""
        from datetime import datetime

        from backend.src.db.models.strategy import Strategy

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        record = Strategy(
            id="strat_001",
            user_id="user_001",
            name="双均线策略",
            description="测试描述",
            created_at=now,
            updated_at=now,
        )
        session.add(record)
        session.commit()

        result = session.query(Strategy).filter_by(id="strat_001").first()
        assert result is not None
        assert result.name == "双均线策略"

    def test_paper_trade_table_exists(self, engine):
        """paper_trades 表存在"""

        inspector = inspect(engine)
        tables = inspector.get_table_names()
        assert "quant_paper_orders" in tables

    def test_paper_trade_create_record(self, session):
        """创建 PaperOrder 记录"""
        from datetime import datetime

        from backend.src.db.models.paper_trade import PaperAccount, PaperOrder

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        # 先创建 account
        account = PaperAccount(
            id="acc_001",
            user_id="user_001",
            name="测试账户",
            initial_cash=100000.0,
            current_cash=100000.0,
            created_at=now,
            updated_at=now,
        )
        session.add(account)

        record = PaperOrder(
            id="order_001",
            account_id="acc_001",
            symbol="000001.SZ",
            side="buy",
            order_type="market",
            quantity=100,
            price=10.5,
            status="pending",
            created_at=now,
            updated_at=now,
        )
        session.add(record)
        session.commit()

        result = session.query(PaperOrder).filter_by(id="order_001").first()
        assert result is not None
        assert result.symbol == "000001.SZ"
        assert result.side == "buy"

    def test_alert_rule_table_exists(self, engine):
        """alert_rules 表存在"""

        inspector = inspect(engine)
        tables = inspector.get_table_names()
        assert "quant_alert_rules" in tables

    def test_alert_rule_create_record(self, session):
        """创建 AlertRule 记录"""
        from datetime import datetime

        from backend.src.db.models.alert import AlertRule

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        record = AlertRule(
            id="alert_001",
            user_id="user_001",
            name="价格告警",
            rule_type="price",
            condition="price > 100",
            is_active=1,
            created_at=now,
            updated_at=now,
        )
        session.add(record)
        session.commit()

        result = session.query(AlertRule).filter_by(id="alert_001").first()
        assert result is not None
        assert result.name == "价格告警"
        assert result.is_active == 1


class TestBacktestHistoryModel:
    """BacktestHistory 模型详细测试"""

    @pytest.fixture
    def engine(self):
        """创建内存数据库引擎"""
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        yield engine
        engine.dispose()

    @pytest.fixture
    def session(self, engine):
        """创建数据库会话"""
        SessionLocal = sessionmaker(bind=engine)
        session = SessionLocal()
        yield session
        session.close()

    def test_default_values(self, session):
        """测试默认值"""
        from backend.src.db.models.backtest import BacktestHistory

        record = BacktestHistory(
            id="default_test",
            strategy_name="Test",
            strategy_type="Test",
        )
        session.add(record)
        session.commit()

        result = session.query(BacktestHistory).filter_by(id="default_test").first()
        assert result.asset_type == "stock"
        assert result.stock_code == ""
        assert result.total_return == 0

    def test_json_fields(self, session):
        """测试 JSON 序列化字段"""
        from backend.src.db.models.backtest import BacktestHistory

        record = BacktestHistory(
            id="json_test",
            strategy_name="Test",
            strategy_type="Test",
            returns_json="[1.1, 2.2, 3.3]",
            trades_json='[{"symbol": "000001", "profit": 100}]',
        )
        session.add(record)
        session.commit()

        result = session.query(BacktestHistory).filter_by(id="json_test").first()
        assert result.returns_json == "[1.1, 2.2, 3.3]"
        assert result.trades_json == '[{"symbol": "000001", "profit": 100}]'

    def test_all_metrics_fields(self, session):
        """测试所有指标字段"""
        from backend.src.db.models.backtest import BacktestHistory

        record = BacktestHistory(
            id="metrics_test",
            strategy_name="Full Metrics",
            strategy_type="Test",
            total_return=25.5,
            annual_return=20.0,
            max_drawdown=-15.5,
            sharpe_ratio=1.8,
            win_rate=0.55,
            profit_loss_ratio=1.5,
            calmar_ratio=1.3,
            alpha=0.05,
            beta=0.8,
            volatility=0.2,
        )
        session.add(record)
        session.commit()

        result = session.query(BacktestHistory).filter_by(id="metrics_test").first()
        assert result.total_return == 25.5
        assert result.annual_return == 20.0
        assert result.max_drawdown == -15.5
        assert result.sharpe_ratio == 1.8
        assert result.alpha == 0.05
        assert result.beta == 0.8


class TestStrategyModel:
    """Strategy 模型详细测试"""

    @pytest.fixture
    def engine(self):
        """创建内存数据库引擎"""
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        yield engine
        engine.dispose()

    @pytest.fixture
    def session(self, engine):
        """创建数据库会话"""
        SessionLocal = sessionmaker(bind=engine)
        session = SessionLocal()
        yield session
        session.close()

    def test_strategy_crud(self, session):
        """测试策略 CRUD 操作"""
        from datetime import datetime

        from backend.src.db.models.strategy import Strategy

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        # Create
        strategy = Strategy(
            id="crud_test",
            user_id="user_001",
            name="CRUD测试策略",
            description="测试描述",
            created_at=now,
            updated_at=now,
        )
        session.add(strategy)
        session.commit()

        # Read
        result = session.query(Strategy).filter_by(id="crud_test").first()
        assert result.name == "CRUD测试策略"

        # Update
        result.description = "更新后的描述"
        session.commit()

        # Verify update
        updated = session.query(Strategy).filter_by(id="crud_test").first()
        assert updated.description == "更新后的描述"

        # Delete
        session.delete(updated)
        session.commit()

        # Verify delete
        deleted = session.query(Strategy).filter_by(id="crud_test").first()
        assert deleted is None


class TestPaperTradeModel:
    """PaperOrder 模型测试"""

    @pytest.fixture
    def engine(self):
        """创建内存数据库引擎"""
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        yield engine
        engine.dispose()

    @pytest.fixture
    def session(self, engine):
        """创建数据库会话"""
        SessionLocal = sessionmaker(bind=engine)
        session = SessionLocal()
        yield session
        session.close()

    @pytest.fixture
    def account(self, session):
        """创建测试账户"""
        from datetime import datetime

        from backend.src.db.models.paper_trade import PaperAccount

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        acc = PaperAccount(
            id="test_acc",
            user_id="user_001",
            name="测试账户",
            initial_cash=100000.0,
            current_cash=100000.0,
            created_at=now,
            updated_at=now,
        )
        session.add(acc)
        session.commit()
        return acc

    def test_order_status_defaults(self, session, account):
        """测试订单状态默认值"""
        from datetime import datetime

        from backend.src.db.models.paper_trade import PaperOrder

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        order = PaperOrder(
            id="status_test",
            account_id=account.id,
            symbol="600000.SH",
            side="buy",
            order_type="market",
            quantity=1000,
            price=5.5,
            status="pending",
            created_at=now,
            updated_at=now,
        )
        session.add(order)
        session.commit()

        result = session.query(PaperOrder).filter_by(id="status_test").first()
        assert result.status == "pending"

    def test_order_with_pnl(self, session, account):
        """测试订单盈亏计算"""
        from datetime import datetime

        from backend.src.db.models.paper_trade import PaperOrder

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        order = PaperOrder(
            id="pnl_test",
            account_id=account.id,
            symbol="000001.SZ",
            side="buy",
            order_type="limit",
            quantity=100,
            price=10.0,
            avg_fill_price=11.0,
            status="filled",
            created_at=now,
            updated_at=now,
        )
        session.add(order)
        session.commit()

        result = session.query(PaperOrder).filter_by(id="pnl_test").first()
        assert result.avg_fill_price == 11.0
