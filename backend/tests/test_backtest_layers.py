"""
Backtest 业务域分层架构测试
============================
覆盖 Model / Service / Router 三层。

运行: python -m pytest backend/tests/test_backtest_layers.py -v
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService, get_backtest_service
from backend.src.shared.schemas.backtest import (
    BacktestHistoryRecord,
    BacktestRequest,
    BacktestResponse,
    BatchBacktestRequest,
    GridParams,
    MACrossParams,
    OptimizeBacktestRequest,
    RSIParams,
    StrategyParams,
)

# ── Model 层测试 ─────────────────────────────────────────────────────────────


class TestBacktestModels:
    """Backtest Pydantic Model 层测试。"""

    def test_backtest_request_minimal(self):
        """BacktestRequest 最小必填字段"""
        req = BacktestRequest(symbol="000001.SZ", strategy="MACross", start_date="2024-01-01", end_date="2024-12-31")
        assert req.symbol == "000001.SZ"
        assert req.strategy == "MACross"
        assert req.initial_capital == 100000
        assert req.commission == 0.001
        assert req.period == "1d"
        assert req.use_multi_timeframe is False

    def test_backtest_request_full(self):
        """BacktestRequest 全字段（新版 strategy_params 子模型）"""
        req = BacktestRequest(
            symbol="000001.SZ",
            strategy="Grid",
            start_date="2024-01-01",
            end_date="2024-12-31",
            initial_capital=500000,
            commission=0.0003,
            benchmark_symbol="000300.SH",
            strategy_type="grid",
            strategy_params=StrategyParams(
                grid=GridParams(
                    grid_size=0.02,
                    grid_count=10,
                    upper_price=15.0,
                    lower_price=10.0,
                    base_price=12.5,
                    base_volume=100,
                    max_position=5,
                ),
                params={"param1": {"value": 10, "default": 5}},
            ),
        )
        assert req.initial_capital == 500000
        assert req.commission == 0.0003
        assert req.benchmark_symbol == "000300.SH"
        assert req.strategy_type == "grid"
        assert req.strategy_params is not None
        assert req.strategy_params.grid is not None
        assert req.strategy_params.grid.grid_size == 0.02
        assert req.strategy_params.grid.grid_count == 10
        assert req.strategy_params.params is not None

    def test_backtest_request_strategy_params(self):
        """BacktestRequest 策略参数（新版 MACross + Bollinger）"""
        from backend.src.shared.schemas.backtest import BollingerParams

        req = BacktestRequest(
            symbol="000001.SZ",
            strategy="BollingerBand",
            start_date="2024-01-01",
            end_date="2024-12-31",
            strategy_params=StrategyParams(
                macross=MACrossParams(fast_period=10, slow_period=30),
                bollinger=BollingerParams(devfactor=2.0),
            ),
        )
        assert req.strategy_params is not None
        assert req.strategy_params.macross.fast_period == 10
        assert req.strategy_params.macross.slow_period == 30
        assert req.strategy_params.bollinger.devfactor == 2.0

    def test_backtest_request_rsi_params(self):
        """BacktestRequest RSI 策略参数（新版子模型）"""
        req = BacktestRequest(
            symbol="000001.SZ",
            strategy="RSI",
            start_date="2024-01-01",
            end_date="2024-12-31",
            strategy_params=StrategyParams(
                rsi=RSIParams(oversold=30, overbought=70),
            ),
        )
        assert req.strategy_params.rsi.oversold == 30
        assert req.strategy_params.rsi.overbought == 70

    def test_strategy_params_sub_models(self):
        """测试所有策略参数子模型"""
        sp = StrategyParams(
            macross=MACrossParams(fast_period=5, slow_period=20),
            grid=GridParams(grid_size=0.01, grid_count=5),
            rsi=RSIParams(oversold=25, overbought=75),
        )
        assert sp.macross.fast_period == 5
        assert sp.grid.grid_count == 5
        assert sp.rsi.oversold == 25

    def test_backtest_response_success(self):
        """BacktestResponse 成功响应"""
        resp = BacktestResponse(data={"summary": {"total_return": 0.15}})
        assert resp.data is not None
        assert resp.error is None
        assert resp.message == "success"

    def test_backtest_response_error(self):
        """BacktestResponse 错误响应"""
        resp = BacktestResponse(error="参数验证失败", message="参数验证失败")
        assert resp.error == "参数验证失败"
        assert resp.data is None

    def test_batch_backtest_request(self):
        """BatchBacktestRequest"""
        base = BacktestRequest(symbol="000001.SZ", strategy="MACross", start_date="2024-01-01", end_date="2024-12-31")
        batch = BatchBacktestRequest(
            symbol_list=["000001.SZ", "000002.SZ", "600000.SH"],
            base_request=base,
        )
        assert len(batch.symbol_list) == 3
        assert batch.base_request.strategy == "MACross"

    def test_optimize_backtest_request(self):
        """OptimizeBacktestRequest"""
        base = BacktestRequest(symbol="000001.SZ", strategy="MACross", start_date="2024-01-01", end_date="2024-12-31")
        opt = OptimizeBacktestRequest(
            base_request=base,
            param_grid={"fast_period": [5, 10, 20], "slow_period": [20, 30, 60]},
            objective="sharpe_ratio",
            top_k=5,
        )
        assert opt.objective == "sharpe_ratio"
        assert opt.top_k == 5
        assert len(opt.param_grid["fast_period"]) == 3

    def test_backtest_history_record(self):
        """BacktestHistoryRecord"""
        record = BacktestHistoryRecord(
            id="abc123",
            strategyName="MACross",
            strategyType="trend",
            assetType="stock",
            stockCode="000001.SZ",
            stockName="平安银行",
            startDate="2024-01-01",
            endDate="2024-12-31",
            totalReturn=0.15,
            sharpeRatio=1.5,
        )
        assert record.id == "abc123"
        assert record.strategyName == "MACross"
        assert record.totalReturn == 0.15
        assert record.sharpeRatio == 1.5
        assert record.returns == []


# ── Service 层测试 ───────────────────────────────────────────────────────────


class TestBacktestService:
    """BacktestService 业务逻辑层测试。"""

    @staticmethod
    def _row(**overrides):
        """构造一条 quant_strategies 行（只覆盖关心的字段）。"""
        base = {
            "id": "s1",
            "user_id": "__system__",
            "name": "策略1",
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
        """把若干条策略行写进**真实**的临时测试库。

        用真实 DB（而非 mock）才能验证 SQL 层的 category / keyword 过滤 ——
        这些过滤正是 DB 化改造后从文件系统搬过来的逻辑。

        只建 ``quant_strategies`` 一张表：不走 ``ensure_test_schema()``（那会引导
        整个 app 组合根，拖入 trading/monitor 等一堆无关依赖），保持本测试聚焦。

        数据隔离由 ``backend/conftest.py`` 保证（``ART_DATA_DIR`` 指向临时目录），
        因此**无需** patch ``SessionLocal`` —— service 读的就是这个临时库。
        """
        from backend.src.db.engine import SessionLocal, engine
        from backend.src.db.models.strategy import Strategy

        # 临时数据根下的 app/ 目录可能还不存在，先建出来
        db_path = engine.url.database
        if db_path:
            import os

            os.makedirs(os.path.dirname(db_path), exist_ok=True)
        Strategy.__table__.create(bind=engine, checkfirst=True)
        with SessionLocal() as db:
            # 先清空：同一进程内多个测试共用这一个临时库，主键会撞
            db.query(Strategy).delete()
            for r in rows:
                db.add(Strategy(**r))
            db.commit()

    def test_get_strategies(self):
        """测试获取策略列表"""
        service = BacktestService()

        self._seed([self._row(id="s1", name="策略1")])
        result = service.get_strategies()
        assert result["error"] is None
        assert len(result["data"]) == 1
        assert result["data"][0]["id"] == "s1"

    def test_get_strategies_error(self):
        """测试获取策略列表异常"""
        service = BacktestService()

        with patch("backend.src.db.engine.SessionLocal", side_effect=Exception("test error")):
            result = service.get_strategies()
            assert result["error"] is not None
            assert result["data"] == []

    def test_get_library_strategies_filter(self):
        """测试策略库筛选（按 category 过滤 DB 行）"""
        service = BacktestService()

        self._seed(
            [
                self._row(id="l1", name="策略1", category="trend"),
                self._row(id="l2", name="策略2", category="mean_reversion"),
            ]
        )
        result = service.get_library_strategies(category="trend")
        assert result["total"] == 1
        assert result["data"][0]["id"] == "l1"

    def test_get_library_strategy_code(self):
        """测试获取策略源码（从 DB 行读 code）"""
        service = BacktestService()

        self._seed([self._row(id="s1", name="策略1", code="print('hello')")])
        result = service.get_library_strategy_code("s1")
        assert result["data"]["code"] == "print('hello')"
        assert result["status"] is None

    def test_get_library_strategy_code_not_found(self):
        """测试获取不存在的策略源码（DB 无此行）"""
        service = BacktestService()

        self._seed([])
        result = service.get_library_strategy_code("nonexistent")
        assert result["status"] == 404
        assert result["data"] is None

    def test_get_indicators(self):
        """测试获取指标列表"""
        service = BacktestService()

        with patch("backend.src.apps.backtrader_engine.data_feeds.get_available_indicators") as mock_ind:
            mock_ind.return_value = [{"name": "SMA"}, {"name": "EMA"}]
            result = service.get_indicators()
            assert len(result["data"]) == 2

    def test_get_backtest_history(self):
        """测试获取回测历史"""
        service = BacktestService()

        with patch("backend.src.db.backtest_history.get_history") as mock_hist:
            mock_hist.return_value = {"list": [{"id": "h1"}], "total": 1}
            result = service.get_backtest_history()
            assert result["error"] is None
            assert result["data"]["total"] == 1

    def test_save_backtest_history(self):
        """测试保存回测历史"""
        service = BacktestService()
        record = MagicMock()

        with patch("backend.src.db.backtest_history.save_history") as mock_save:
            mock_save.return_value = {"id": "h1"}
            result = service.save_backtest_history(record)
            assert result["error"] is None

    def test_delete_backtest_history(self):
        """测试删除回测历史"""
        service = BacktestService()

        with patch("backend.src.db.backtest_history.delete_history") as mock_del:
            mock_del.return_value = True
            result = service.delete_backtest_history("h1")
            assert result["data"]["success"] is True

    def test_upload_csv_valid(self):
        """测试 CSV 上传成功"""
        service = BacktestService()
        # 最小有效 CSV
        csv_content = b"date,open,high,low,close,volume\n2024-01-01,10,11,9,10.5,1000\n"
        data, error, status = service.upload_csv("test.csv", csv_content)
        assert error is None
        assert data is not None
        assert "file_id" in data
        assert data["columns"] == ["date", "open", "high", "low", "close", "volume"]
        assert data["row_count"] == 1

    def test_upload_csv_invalid_suffix(self):
        """测试 CSV 上传失败（错误后缀）"""
        service = BacktestService()
        data, error, status = service.upload_csv("test.exe", b"content")
        assert error is not None
        assert status == 400

    def test_upload_csv_too_large(self):
        """测试 CSV 上传失败（文件过大）"""
        service = BacktestService()
        large_content = b"a" * (10 * 1024 * 1024 + 1)
        data, error, status = service.upload_csv("test.csv", large_content)
        assert error is not None
        assert status == 413

    def test_upload_csv_empty(self):
        """测试 CSV 上传失败（空文件）"""
        service = BacktestService()
        # 只有 header 没有 data
        csv_content = b"date,open\n"
        data, error, status = service.upload_csv("test.csv", csv_content)
        assert error is not None
        assert status == 400

    def test_singleton_get_backtest_service(self):
        """测试 get_backtest_service 单例"""
        s1 = get_backtest_service()
        s2 = get_backtest_service()
        assert s1 is s2
        assert isinstance(s1, BacktestService)
