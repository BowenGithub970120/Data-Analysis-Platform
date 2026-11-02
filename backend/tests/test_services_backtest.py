"""
Tests for BacktestService
"""

import tempfile
from unittest.mock import MagicMock, patch


class TestBacktestServiceStrategies:
    """Test BacktestService strategy-related methods"""

    @staticmethod
    def _row(**overrides):
        """构造一条 quant_strategies 行（只覆盖关心的字段）。"""
        base = {
            "id": "s1",
            "user_id": "__system__",
            "name": "Lib1",
            "description": "描述",
            "code": "",
            "params": "[]",
            "category": "",
            "owner_scope": "system",
            "origin": "library",
            "created_at": "2026-01-01 00:00:00",
            "updated_at": "2026-01-01 00:00:00",
        }
        base.update(overrides)
        return base

    @staticmethod
    def _seed(rows):
        """把策略行写进**真实**的临时测试库。

        用真实 DB（而非 mock）才能验证 SQL 层的 category / keyword 过滤 ——
        这些过滤正是 DB 化改造后从文件系统搬过来的逻辑。

        只建 ``quant_strategies`` 一张表：不走 ``ensure_test_schema()``（那会引导
        整个 app 组合根，拖入 trading/monitor 等一堆无关依赖），保持本测试聚焦。
        数据隔离由 ``backend/conftest.py`` 保证（``ART_DATA_DIR`` 指向临时目录）。
        """
        import os

        from backend.src.db.engine import SessionLocal, engine
        from backend.src.db.models.strategy import Strategy

        db_path = engine.url.database
        if db_path:
            os.makedirs(os.path.dirname(db_path), exist_ok=True)
        Strategy.__table__.create(bind=engine, checkfirst=True)
        with SessionLocal() as db:
            # 先清空：同一进程内多个测试共用这一个临时库，主键会撞
            db.query(Strategy).delete()
            for r in rows:
                db.add(Strategy(**r))
            db.commit()

    def test_get_strategies_success(self):
        """Test get_strategies returns strategy list"""
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        service = BacktestService()

        self._seed([self._row(id="sma", name="SMA")])
        result = service.get_strategies()

        assert "data" in result
        assert "error" in result

    def test_get_strategies_error(self):
        """Test get_strategies handles error"""
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        service = BacktestService()

        with patch("backend.src.db.engine.SessionLocal", side_effect=Exception("Strategy loading failed")):
            result = service.get_strategies()

            assert result["data"] == []
            assert result["error"] is not None
            assert result["message"] == "failed"

    def test_get_library_strategies_success(self):
        """Test get_library_strategies returns list"""
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        service = BacktestService()

        self._seed(
            [
                self._row(id="lib1", name="Lib1", category="trend"),
                self._row(id="lib2", name="Lib2", category="mean_reversion"),
            ]
        )
        result = service.get_library_strategies()

        assert "data" in result
        assert result["total"] == 2

    def test_get_library_strategies_filter_category(self):
        """Test get_library_strategies filters by category"""
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        service = BacktestService()

        self._seed(
            [
                self._row(id="lib1", name="Lib1", category="trend"),
                self._row(id="lib2", name="Lib2", category="mean_reversion"),
            ]
        )
        result = service.get_library_strategies(category="trend")

        assert all(item.get("category") == "trend" for item in result["data"])

    def test_get_library_strategies_filter_keyword(self):
        """Test get_library_strategies filters by keyword"""
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        service = BacktestService()

        self._seed(
            [
                self._row(
                    id="ma_strategy",
                    name="Moving Average",
                    description="Trend following",
                    category="trend",
                ),
                self._row(
                    id="rsi_strategy",
                    name="RSI",
                    description="Mean reversion",
                    category="mean_reversion",
                ),
            ]
        )

        # Search for "Moving" which should match "Moving Average"
        result = service.get_library_strategies(keyword="Moving")

        # "Moving" should match "Moving Average" (case-insensitive)
        assert len(result["data"]) >= 1
        assert any("Moving Average" in item.get("name", "") for item in result["data"])

        # Search for "Trend" should match "Moving Average" (description contains "Trend")
        result2 = service.get_library_strategies(keyword="Trend")
        assert len(result2["data"]) >= 1

    def test_get_library_strategies_error(self):
        """Test get_library_strategies handles error"""
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        service = BacktestService()

        with patch("backend.src.db.engine.SessionLocal", side_effect=Exception("Failed")):
            result = service.get_library_strategies()

            assert result["data"] == []
            assert result["total"] == 0
            assert result["error"] is not None

    def test_get_library_strategy_code_found(self):
        """Test get_library_strategy_code returns code"""
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        service = BacktestService()

        self._seed([self._row(id="test_id", name="Test", code="print('strategy')")])
        result = service.get_library_strategy_code("test_id")

        assert result["data"] is not None
        assert result["data"]["code"] == "print('strategy')"
        assert result["error"] is None

    def test_get_library_strategy_code_not_found(self):
        """Test get_library_strategy_code returns error for nonexistent"""
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        service = BacktestService()

        self._seed([])
        result = service.get_library_strategy_code("nonexistent")

        assert result["data"] is None
        assert result["status"] == 404
        assert "not_found" in result["message"]


class TestBacktestServiceIndicators:
    """Test BacktestService indicator-related methods"""

    def test_get_indicators_success(self):
        """Test get_indicators returns list"""
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        service = BacktestService()

        with patch("backend.src.apps.backtrader_engine.data_feeds.get_available_indicators") as mock_get:
            mock_get.return_value = ["SMA", "EMA", "RSI"]

            result = service.get_indicators()

            assert result["data"] == ["SMA", "EMA", "RSI"]

    def test_get_indicators_error(self):
        """Test get_indicators handles error"""
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        service = BacktestService()

        with patch("backend.src.apps.backtrader_engine.data_feeds.get_available_indicators") as mock_get:
            mock_get.side_effect = Exception("Failed")

            result = service.get_indicators()

            assert result["data"] == []
            assert result["error"] is not None


class TestBacktestServiceHistory:
    """Test BacktestService history-related methods"""

    def test_get_backtest_history_success(self):
        """Test get_backtest_history returns data"""
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        service = BacktestService()

        with patch("backend.src.db.backtest_history.get_history") as mock_get:
            mock_get.return_value = [{"id": "1", "result": {}}]

            result = service.get_backtest_history()

            assert "data" in result
            assert result["error"] is None

    def test_get_backtest_history_with_filters(self):
        """Test get_backtest_history with filters"""
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        service = BacktestService()

        with patch("backend.src.db.backtest_history.get_history") as mock_get:
            mock_get.return_value = []

            _result = service.get_backtest_history(strategy_id="sma", stock_code="000001.SZ", limit=50, offset=10)

            mock_get.assert_called_once_with(strategy_id="sma", stock_code="000001.SZ", limit=50, offset=10)

    def test_get_backtest_history_error(self):
        """Test get_backtest_history handles error"""
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        service = BacktestService()

        with patch("backend.src.db.backtest_history.get_history") as mock_get:
            mock_get.side_effect = Exception("DB error")

            result = service.get_backtest_history()

            assert "data" in result
            assert result["error"] is not None

    def test_save_backtest_history_success(self):
        """Test save_backtest_history returns data"""
        from pydantic import BaseModel

        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        service = BacktestService()
        mock_record = MagicMock(spec=BaseModel)
        mock_record.model_dump.return_value = {"id": "test"}

        with patch("backend.src.db.backtest_history.save_history") as mock_save:
            mock_save.return_value = {"id": "test", "status": "saved"}

            result = service.save_backtest_history(mock_record)

            assert result["data"] is not None
            assert result["error"] is None

    def test_save_backtest_history_error(self):
        """Test save_backtest_history handles error"""
        from pydantic import BaseModel

        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        service = BacktestService()
        mock_record = MagicMock(spec=BaseModel)
        mock_record.model_dump.return_value = {}

        with patch("backend.src.db.backtest_history.save_history") as mock_save:
            mock_save.side_effect = Exception("Save failed")

            result = service.save_backtest_history(mock_record)

            assert result["data"] is None
            assert result["error"] is not None

    def test_delete_backtest_history_success(self):
        """Test delete_backtest_history returns success"""
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        service = BacktestService()

        with patch("backend.src.db.backtest_history.delete_history") as mock_delete:
            mock_delete.return_value = True

            result = service.delete_backtest_history("record-123")

            assert result["data"]["success"] is True

    def test_delete_backtest_history_error(self):
        """Test delete_backtest_history handles error"""
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        service = BacktestService()

        with patch("backend.src.db.backtest_history.delete_history") as mock_delete:
            mock_delete.side_effect = Exception("Delete failed")

            result = service.delete_backtest_history("record-123")

            assert result["data"]["success"] is False


class TestBacktestServiceCSVUpload:
    """Test BacktestService CSV upload methods"""

    def test_upload_csv_invalid_suffix(self):
        """Test upload_csv rejects non-CSV files"""
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        service = BacktestService()

        result = service.upload_csv("test.txt", b"data")

        assert result[0] is None
        assert "CSV" in result[1]
        assert result[2] == 400

    def test_upload_csv_file_too_large(self):
        """Test upload_csv rejects large files"""
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        service = BacktestService()

        # Create content larger than 10MB
        large_content = b"x" * (11 * 1024 * 1024)

        result = service.upload_csv("test.csv", large_content)

        assert result[0] is None
        assert "文件过大" in result[1]
        assert result[2] == 413

    def test_upload_csv_success(self):
        """Test upload_csv processes valid CSV"""
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        service = BacktestService()

        csv_content = b"date,open,high,low,close,volume\n2024-01-01,10,11,9,10.5,1000\n"

        with patch(
            "backend.src.apps.backtest.infrastructure.backtest_service.tempfile.gettempdir",
            return_value=tempfile.gettempdir(),
        ):
            result = service.upload_csv("test.csv", csv_content)

        assert result[0] is not None
        assert result[1] is None
        assert result[2] is None
        assert "file_id" in result[0]
        assert "columns" in result[0]
        assert "preview" in result[0]

    def test_upload_csv_empty_file(self):
        """Test upload_csv rejects empty CSV"""
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        service = BacktestService()

        with patch(
            "backend.src.apps.backtest.infrastructure.backtest_service.tempfile.gettempdir",
            return_value=tempfile.gettempdir(),
        ):
            result = service.upload_csv("empty.csv", b"date,close\n")

        assert result[0] is None
        assert "空" in result[1]


class TestBacktestServiceSingleton:
    """Test singleton functionality"""

    def test_get_backtest_service(self):
        """Test get_backtest_service returns singleton"""
        # Reset singleton
        import backend.src.apps.backtest.infrastructure.backtest_service as module
        from backend.src.apps.backtest.infrastructure.backtest_service import get_backtest_service

        module._backtest_service_instance = None

        service1 = get_backtest_service()
        service2 = get_backtest_service()

        assert service1 is service2
        assert isinstance(service1, module.BacktestService)
