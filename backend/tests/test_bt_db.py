"""db 模块测试（base, backtest_history, registry, async_engine）。

从 test_backtrader_misc_boost.py 拆分而来（原文件 2489 行，按功能模块拆分）。
"""

import logging
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

logger = logging.getLogger(__name__)


# --- db tests ---


class TestBase:
    def test_is_declarative_base(self):
        from sqlalchemy.orm import DeclarativeBase

        from backend.src.db.base import Base

        assert issubclass(Base, DeclarativeBase)

    def test_extend_existing(self):
        from backend.src.db.base import Base

        assert Base.__table_args__ == {"extend_existing": True}


class TestBacktestHistoryDictToOrm:
    def test_basic_conversion(self):
        from backend.src.db.backtest_history import _dict_to_orm

        record = {
            "strategy_id": "MACross",
            "strategy_name": "MA Cross",
            "total_return": 0.15,
            "sharpe_ratio": 1.5,
            "win_rate": "60%",
            "trades": [1, 2, 3],
            "equityCurve": [{"date": "d1", "value": 100}],
        }
        orm = _dict_to_orm(record)
        assert orm.strategy_id == "MACross"
        assert orm.strategy_name == "MA Cross"
        assert orm.id is not None

    def test_camel_case_keys(self):
        from backend.src.db.backtest_history import _dict_to_orm

        record = {
            "strategyId": "DualMA",
            "strategyName": "Dual MA",
            "totalReturn": "15.5%",
            "sharpeRatio": 1.5,
            "maxDrawdown": "5.0%",
        }
        orm = _dict_to_orm(record)
        assert orm.strategy_id == "DualMA"
        assert orm.strategy_name == "Dual MA"

    def test_default_values(self):
        from backend.src.db.backtest_history import _dict_to_orm

        orm = _dict_to_orm({})
        assert orm.id is not None
        assert orm.strategy_name == "未命名策略"
        assert orm.asset_type == "stock"

    def test_summary_json(self):
        from backend.src.db.backtest_history import _dict_to_orm

        record = {"summary": {"total_return": 0.15}}
        orm = _dict_to_orm(record)
        assert orm.summary_json is not None

    def test_benchmark_data(self):
        from backend.src.db.backtest_history import _dict_to_orm

        record = {
            "benchmark_symbol": "000300.SH",
            "relativeReturn": 5.0,
        }
        orm = _dict_to_orm(record)
        assert orm.benchmark_symbol == "000300.SH"

    def test_note_nullable(self):
        from backend.src.db.backtest_history import _dict_to_orm

        orm = _dict_to_orm({"note": None})
        assert orm.note is None

    def test_alpha_beta(self):
        from backend.src.db.backtest_history import _dict_to_orm

        record = {"alpha": 0.02, "beta": 1.1, "volatility": 0.25}
        orm = _dict_to_orm(record)
        assert orm.alpha is not None
        assert orm.beta is not None


class TestDatabaseRegistry:
    def test_register(self):
        from backend.src.db.registry import DatabaseRegistry

        reg = DatabaseRegistry()
        reg.register("test_db", Path("/tmp/test.db"))
        assert "test_db" in reg._db_paths

    def test_register_primary(self):
        from backend.src.db.registry import DatabaseRegistry

        reg = DatabaseRegistry()
        reg.register("main", Path("/tmp/main.db"), is_primary=True)
        assert reg.primary_path == Path("/tmp/main.db")

    def test_get_path(self):
        from backend.src.db.registry import DatabaseRegistry

        reg = DatabaseRegistry()
        reg.register("mydb", Path("/tmp/my.db"))
        assert reg.get_path("mydb") == Path("/tmp/my.db")

    def test_get_path_missing(self):
        from backend.src.db.registry import DatabaseRegistry

        reg = DatabaseRegistry()
        with pytest.raises(KeyError):
            reg.get_path("missing")

    def test_repr(self):
        from backend.src.db.registry import DatabaseRegistry

        reg = DatabaseRegistry()
        reg.register("a", Path("/tmp/a.db"))
        reg.register("b", Path("/tmp/b.db"))
        r = repr(reg)
        assert "DatabaseRegistry" in r
        assert "2" in r

    def test_get_engine_missing(self):
        from backend.src.db.registry import DatabaseRegistry

        reg = DatabaseRegistry()
        with pytest.raises(KeyError):
            reg.get_engine("missing")

    def test_dispose_all(self):
        from backend.src.db.registry import DatabaseRegistry

        reg = DatabaseRegistry()
        reg.register("test", Path("/tmp/test.db"))
        mock_engine = MagicMock()
        reg._engines["test"] = mock_engine
        reg.dispose_all()
        mock_engine.dispose.assert_called_once()
        assert len(reg._engines) == 0

    def test_get_session_factory(self):
        from backend.src.db.registry import DatabaseRegistry

        reg = DatabaseRegistry()
        with (
            patch("backend.src.db.registry.create_engine") as mock_create,
            patch("backend.src.db.registry.event"),
            patch("backend.src.db.registry._setup_slow_query_logging"),
        ):
            mock_engine = MagicMock()
            mock_create.return_value = mock_engine
            reg.register("test", Path("/tmp/test.db"))
            factory = reg.get_session_factory("test")
            assert factory is not None

    def test_get_all_stats(self):
        from backend.src.db.registry import DatabaseRegistry

        reg = DatabaseRegistry()
        import tempfile

        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.db"
            reg.register("test", db_path)
            reg.get_engine("test")  # Create engine
            stats = reg.get_all_stats()
            assert "databases" in stats
            assert "test" in stats["databases"]
            assert stats["total_databases"] == 1


# --- async_engine tests ---


class TestBuildAsyncUrl:
    def test_postgresql(self):
        from backend.src.db.async_engine import _build_async_url

        assert _build_async_url("postgresql://user:pass@host/db") == "postgresql+asyncpg://user:pass@host/db"

    def test_sqlite(self):
        from backend.src.db.async_engine import _build_async_url

        assert _build_async_url("sqlite:///test.db") == "sqlite+aiosqlite:///test.db"

    def test_already_async(self):
        from backend.src.db.async_engine import _build_async_url

        url = "postgresql+asyncpg://user:pass@host/db"
        assert _build_async_url(url) == url

    def test_unknown_passthrough(self):
        from backend.src.db.async_engine import _build_async_url

        assert _build_async_url("mysql://host/db") == "mysql://host/db"


class TestGetAsyncPoolStatsNotInitialized:
    def test_not_initialized(self):
        import backend.src.db.async_engine as ae
        from backend.src.db.async_engine import get_async_pool_stats

        old = ae._async_engine
        ae._async_engine = None
        stats = get_async_pool_stats()
        assert stats["status"] == "not_initialized"
        ae._async_engine = old
