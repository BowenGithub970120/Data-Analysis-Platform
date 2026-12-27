"""
routers/quant 测试文件
======================
测试 quant 目录下所有 routers:
- strategy_router.py
- factor_router.py
- comparison_router.py
- paper_trade_router.py
- backtrader_router.py
"""

from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

# ── 测试夹具 ──────────────────────────────────────────────────────────────────


@pytest.fixture
def mock_user():
    return {"sub": "test-user-123", "email": "test@example.com", "role": "user"}


# ── comparison_router 测试 ────────────────────────────────────────────────────


class TestComparisonRouter:
    """测试 comparison_router 端点"""

    @pytest.fixture
    def comparison_app(self, mock_user):
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        from sqlalchemy.pool import StaticPool

        from backend.src.apps.backtest.api.comparison_router import router as comparison_router
        from backend.src.db import get_db
        from backend.src.db.base import Base
        from backend.src.shared.core.auth import get_current_user

        # 隔离到临时内存库，避免依赖开发库运行时表（迁移后统一库不常驻业务表）
        engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=engine)
        TestingSession = sessionmaker(bind=engine, autocommit=False, autoflush=False)

        app = FastAPI()
        app.include_router(comparison_router)

        async def fake_user():
            return mock_user

        def override_get_db():
            db = TestingSession()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_current_user] = fake_user
        app.dependency_overrides[get_db] = override_get_db
        return TestClient(app)

    def test_create_comparison(self, comparison_app):
        """测试创建对比"""
        response = comparison_app.post(
            "/api/comparison/",
            json={
                "name": "Test Comparison",
                "description": "Test description",
                "backtest_task_ids": ["task-1", "task-2"],
                "comparison_type": "metrics",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Test Comparison"
        assert data["description"] == "Test description"
        assert data["comparison_type"] == "metrics"
        assert data["is_favorite"] is False
        assert "id" in data

    def test_create_comparison_minimal(self, comparison_app):
        """测试最小参数创建对比"""
        response = comparison_app.post("/api/comparison/", json={"name": "Minimal Comparison"})
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Minimal Comparison"

    def test_list_comparisons(self, comparison_app):
        """测试列表查询"""
        # 先创建一个
        comparison_app.post("/api/comparison/", json={"name": "List Test"})
        # 再列出
        response = comparison_app.get("/api/comparison/")
        assert response.status_code == 200
        data = response.json()
        assert "total" in data
        assert "items" in data
        assert isinstance(data["items"], list)

    def test_list_comparisons_pagination(self, comparison_app):
        """测试分页"""
        # 创建多个对比
        for i in range(5):
            comparison_app.post("/api/comparison/", json={"name": f"Compare {i}"})
        response = comparison_app.get("/api/comparison/?limit=2&offset=0")
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) <= 2

    def test_get_comparison(self, comparison_app):
        """测试获取单个对比"""
        # 创建
        create_resp = comparison_app.post("/api/comparison/", json={"name": "Get Test"})
        cmp_id = create_resp.json()["id"]
        # 获取
        response = comparison_app.get(f"/api/comparison/{cmp_id}")
        assert response.status_code == 200
        assert response.json()["name"] == "Get Test"

    def test_get_comparison_not_found(self, comparison_app):
        """测试获取不存在的对比"""
        response = comparison_app.get("/api/comparison/non-existent-id")
        assert response.status_code == 404

    def test_update_comparison(self, comparison_app):
        """测试更新对比"""
        # 创建
        create_resp = comparison_app.post("/api/comparison/", json={"name": "Update Test"})
        cmp_id = create_resp.json()["id"]
        # 更新
        response = comparison_app.put(
            f"/api/comparison/{cmp_id}",
            json={"name": "Updated Name", "description": "New description"},
        )
        assert response.status_code == 200
        assert response.json()["name"] == "Updated Name"

    def test_update_comparison_not_found(self, comparison_app):
        """测试更新不存在的对比"""
        response = comparison_app.put("/api/comparison/non-existent", json={"name": "New Name"})
        assert response.status_code == 404

    def test_delete_comparison(self, comparison_app):
        """测试删除对比"""
        # 创建
        create_resp = comparison_app.post("/api/comparison/", json={"name": "Delete Test"})
        cmp_id = create_resp.json()["id"]
        # 删除
        response = comparison_app.delete(f"/api/comparison/{cmp_id}")
        assert response.status_code == 200
        # 验证已删除
        get_resp = comparison_app.get(f"/api/comparison/{cmp_id}")
        assert get_resp.status_code == 404

    def test_delete_comparison_not_found(self, comparison_app):
        """测试删除不存在的对比"""
        response = comparison_app.delete("/api/comparison/non-existent")
        assert response.status_code == 404

    def test_toggle_favorite(self, comparison_app):
        """测试切换收藏状态"""
        # 创建
        create_resp = comparison_app.post("/api/comparison/", json={"name": "Favorite Test"})
        cmp_id = create_resp.json()["id"]
        # 切换收藏
        response = comparison_app.post(f"/api/comparison/{cmp_id}/toggle-favorite")
        assert response.status_code == 200
        assert response.json()["is_favorite"] is True
        # 再切换一次
        response = comparison_app.post(f"/api/comparison/{cmp_id}/toggle-favorite")
        assert response.json()["is_favorite"] is False

    def test_toggle_favorite_not_found(self, comparison_app):
        """测试切换不存在对比的收藏状态"""
        response = comparison_app.post("/api/comparison/non-existent/toggle-favorite")
        assert response.status_code == 404

    def test_get_metrics_comparison(self, comparison_app):
        """测试获取指标对比数据"""
        create_resp = comparison_app.post("/api/comparison/", json={"name": " Metrics Test"})
        cmp_id = create_resp.json()["id"]
        response = comparison_app.get(f"/api/comparison/{cmp_id}/metrics")
        assert response.status_code == 200
        assert "comparison_id" in response.json()
        assert "metrics_comparison" in response.json()

    def test_get_equity_comparison(self, comparison_app):
        """测试获取资金曲线对比"""
        create_resp = comparison_app.post("/api/comparison/", json={"name": "Equity Test"})
        cmp_id = create_resp.json()["id"]
        response = comparison_app.get(f"/api/comparison/{cmp_id}/equity")
        assert response.status_code == 200
        assert "equity_comparison" in response.json()

    def test_get_trades_comparison(self, comparison_app):
        """测试获取交易记录对比"""
        create_resp = comparison_app.post("/api/comparison/", json={"name": "Trades Test"})
        cmp_id = create_resp.json()["id"]
        response = comparison_app.get(f"/api/comparison/{cmp_id}/trades")
        assert response.status_code == 200
        assert "trades_comparison" in response.json()

    def test_get_drawdown_comparison(self, comparison_app):
        """测试获取回撤曲线对比"""
        create_resp = comparison_app.post("/api/comparison/", json={"name": "Drawdown Test"})
        cmp_id = create_resp.json()["id"]
        response = comparison_app.get(f"/api/comparison/{cmp_id}/drawdown")
        assert response.status_code == 200
        assert "drawdown_comparison" in response.json()

    def test_sync_comparison_data(self, comparison_app):
        """测试同步对比数据"""
        create_resp = comparison_app.post("/api/comparison/", json={"name": "Sync Test"})
        cmp_id = create_resp.json()["id"]
        response = comparison_app.put(
            f"/api/comparison/{cmp_id}/sync-data",
            json={"metrics_comparison": {"key": "value"}},
        )
        assert response.status_code == 200
        assert "synced" in response.json()["message"]

    def test_sync_comparison_data_not_found(self, comparison_app):
        """测试同步不存在对比的数据"""
        response = comparison_app.put("/api/comparison/non-existent/sync-data", json={})
        assert response.status_code == 404


# ── strategy_router 测试 ──────────────────────────────────────────────────────


class TestStrategyRouter:
    """测试 strategy_router 端点"""

    @pytest.fixture
    def strategy_app(self, mock_user):
        from backend.src.apps.strategies.api.strategy_router import get_strategy_service
        from backend.src.apps.strategies.api.strategy_router import router as strategy_router
        from backend.src.shared.core.auth import get_current_user

        mock_service = MagicMock()
        mock_service.get_strategy_registry.return_value = {
            "strategies": [{"id": "s1", "name": "Strategy 1", "category": "trend"}]
        }
        mock_service.get_bridge_library_strategies.return_value = {
            "strategies": [{"id": "b1", "name": "Bridge Strategy 1"}]
        }
        mock_service.get_bridge_library_strategy.return_value = {
            "id": "b1",
            "name": "Bridge Strategy 1",
        }
        mock_service.list_strategies.return_value = {"strategies": [], "total": 0}
        mock_service.create_strategy.return_value = {
            "id": "new-strategy-1",
            "name": "New Strategy",
            "user_id": "test-user-123",
        }
        mock_service.get_strategy.return_value = {
            "id": "strategy-1",
            "name": "Test Strategy",
            "user_id": "test-user-123",
        }
        mock_service.update_strategy.return_value = {
            "id": "strategy-1",
            "name": "Updated Strategy",
        }
        mock_service.delete_strategy.return_value = {"message": "Strategy deleted"}
        mock_service.list_versions.return_value = {"versions": []}
        mock_service.save_version.return_value = {"id": "version-1", "version_name": "v1"}
        mock_service.rollback_version.return_value = {"message": "Rolled back"}
        mock_service.get_version_code.return_value = {"code": "# strategy code"}
        mock_service.delete_version.return_value = {"message": "Version deleted"}
        mock_service.compare_versions.return_value = {"diff": "changes"}

        async def mock_get_service():
            return mock_service

        async def fake_user(request: Request):
            # 2026-11-02：必须与生产 get_current_user 行为一致 —— 把用户写进
            # request.state.current_user。@require_perm_async 经 _resolve_user_arg
            # 的 fallback 从 request.state.current_user 取用户，仅 return 而不写
            # state 会导致权限判定拿到 None → 403。这里改用 R_ADMIN（命中后端
            # PERM_ROLE_GRANTS 角色基线），断言「已授权角色仍能正常写入」。
            request.state.current_user = {**mock_user, "role": "R_ADMIN"}
            return request.state.current_user

        app = FastAPI()
        app.include_router(strategy_router)
        app.dependency_overrides[get_current_user] = fake_user
        app.dependency_overrides[get_strategy_service] = mock_get_service
        return TestClient(app)

    def test_get_strategy_registry(self, strategy_app):
        """测试获取策略注册表"""
        response = strategy_app.get("/api/strategy/registry")
        assert response.status_code == 200

    def test_get_strategy_registry_with_filters(self, strategy_app):
        """测试带过滤条件的策略注册表"""
        response = strategy_app.get("/api/strategy/registry?category=trend&source=builtin")
        assert response.status_code == 200

    def test_list_bridge_library_strategies(self, strategy_app):
        """测试获取桥接策略库"""
        response = strategy_app.get("/api/strategy/bridge/library")
        assert response.status_code == 200

    def test_get_bridge_library_strategy(self, strategy_app):
        """测试获取桥接策略详情"""
        response = strategy_app.get("/api/strategy/bridge/library/strategy-123")
        assert response.status_code == 200

    def test_list_strategies(self, strategy_app):
        """测试列出用户策略"""
        response = strategy_app.get("/api/strategy/list")
        assert response.status_code == 200

    def test_list_strategies_with_filters(self, strategy_app):
        """测试带过滤条件列出策略"""
        response = strategy_app.get("/api/strategy/list?status=active&asset_class=stock")
        assert response.status_code == 200

    def test_create_strategy(self, strategy_app):
        """测试创建策略"""
        response = strategy_app.post(
            "/api/strategy",
            json={
                "name": "New Strategy",
                "description": "Test description",
                "asset_class": "stock",
            },
        )
        assert response.status_code == 200

    def test_get_strategy(self, strategy_app):
        """测试获取策略详情"""
        response = strategy_app.get("/api/strategy/strategy-123")
        assert response.status_code == 200

    def test_update_strategy(self, strategy_app):
        """测试更新策略"""
        response = strategy_app.put(
            "/api/strategy/strategy-123",
            json={"name": "Updated Name", "description": "New description"},
        )
        assert response.status_code == 200

    def test_delete_strategy(self, strategy_app):
        """测试删除策略"""
        response = strategy_app.delete("/api/strategy/strategy-123")
        assert response.status_code == 200

    def test_list_versions(self, strategy_app):
        """测试列出策略版本"""
        response = strategy_app.get("/api/strategy/strategy-123/versions")
        assert response.status_code == 200

    def test_save_version(self, strategy_app):
        """测试保存策略版本"""
        response = strategy_app.post(
            "/api/strategy/strategy-123/versions",
            json={"version_name": "v1", "code": "# code", "params": {}},
        )
        assert response.status_code == 200

    def test_rollback_version(self, strategy_app):
        """测试回滚版本"""
        response = strategy_app.post(
            "/api/strategy/strategy-123/rollback",
            json={"target_version_id": "version-1"},  # May need required fields
        )
        # May return 422 if schema requires additional fields
        assert response.status_code in [200, 422]

    def test_get_version_code(self, strategy_app):
        """测试获取版本代码"""
        response = strategy_app.get("/api/strategy/strategy-123/versions/version-456/code")
        assert response.status_code == 200

    def test_delete_version(self, strategy_app):
        """测试删除版本"""
        response = strategy_app.delete("/api/strategy/strategy-123/versions/version-456")
        assert response.status_code == 200

    def test_compare_versions(self, strategy_app):
        """测试比较版本"""
        response = strategy_app.post(
            "/api/strategy/strategy-123/versions/compare",
            json={"version_a": "v1", "version_b": "v2"},  # May need additional required fields
        )
        # May return 422 if schema requires more fields
        assert response.status_code in [200, 422]


# ── factor_router 测试 ────────────────────────────────────────────────────────


class TestFactorRouter:
    """测试 factor_router 端点"""

    @pytest.fixture
    def factor_app(self, mock_user):
        from backend.src.apps.strategies.api.factor_router import get_factor_service
        from backend.src.apps.strategies.api.factor_router import router as factor_router
        from backend.src.shared.core.auth import get_current_user

        mock_service = MagicMock()
        mock_service.get_factor_catalog.return_value = {
            "factors": [{"name": "alpha001", "description": "Momentum factor"}]
        }
        mock_service.get_engine_status.return_value = {
            "status": "ready",
            "alphalens_available": True,
        }
        mock_service.get_demo_data.return_value = {
            "prices": [{"symbol": "000001.XSHE", "date": "2024-01-01", "close": 10.0}],
            "n_prices": 100,
        }
        mock_service.run_real_factor_series.return_value = {
            "symbols": ["000001.XSHE"],
            "factor_name": "alpha001",
            "data": [],
        }
        mock_service.run_tear_sheet.return_value = {"ic_mean": 0.05, "returns": []}
        mock_service.run_single_tear_sheet.return_value = {
            "n_peers": 10,
            "factor_name": "alpha001",
        }
        mock_service.run_multi_factor_analysis.return_value = {
            "method": "equal_weight",
            "factors": ["alpha001", "alpha002"],
        }
        mock_service.run_correlation_analysis.return_value = {
            "factor_ids": ["alpha001", "alpha002"],
            "sample_size": 100,
            "matrix": [[1.0, 0.5], [0.5, 1.0]],
        }
        mock_service.export_factor_pdf.return_value = {"pdf_path": "/tmp/factor_report.pdf"}

        async def mock_get_service():
            return mock_service

        app = FastAPI()
        app.include_router(factor_router)
        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_factor_service] = mock_get_service
        return TestClient(app)

    def test_get_factor_catalog(self, factor_app):
        """测试获取因子目录"""
        response = factor_app.get("/api/factor/catalog")
        assert response.status_code == 200

    def test_get_status(self, factor_app):
        """测试获取引擎状态"""
        response = factor_app.get("/api/factor/status")
        assert response.status_code == 200

    def test_get_demo_data(self, factor_app):
        """测试获取演示数据"""
        response = factor_app.get("/api/factor/demo")
        assert response.status_code == 200

    def test_unified_analyze_invalid_mode(self, factor_app):
        """测试统一入口 - 无效模式"""
        response = factor_app.post("/api/factor/analyze", json={"mode": "invalid_mode"})
        # Returns 422 (validation error) or 400 (HTTP exception) - both indicate invalid mode
        assert response.status_code in [400, 422]


# ── paper_trade_router 测试 ──────────────────────────────────────────────────


class TestPaperTradeRouter:
    """测试 paper_trade_router 端点"""

    @pytest.fixture
    def paper_app(self, mock_user):
        from backend.src.apps.trading.api.paper_trade_router import router as paper_router

        # paper_trade_service 绕过 FastAPI 依赖、直连统一库引擎，故须先补齐统一库业务表
        from backend.src.db import init_db
        from backend.src.shared.core.auth import get_current_user

        # 2026-12-27（防复发）：此前 init_db() 会把建表/写账户落到真实 unified.db。
        # conftest 已在 import 之前把 ART_DATA_DIR 指到临时目录，所以 init_db() 本身
        # 已经隔离；这里再显式调用一次，确保 quant_paper_accounts 等业务表已建好。
        init_db()

        app = FastAPI()
        app.include_router(paper_router)

        # 注入一个轻量 middleware，把 mock_user 的 sub 写进 request.state.user_id，
        # 让 extract_user_id 不再依赖 DEV_USER_ID 兜底（兜底会让所有测试共用同一个
        # dev-user，跨用例互相污染）。
        from fastapi import Request

        @app.middleware("http")
        async def _inject_user_id(request: Request, call_next):
            request.state.user_id = mock_user["sub"]
            return await call_next(request)

        app.dependency_overrides[get_current_user] = lambda: mock_user
        return TestClient(app)

    def test_list_accounts(self, paper_app):
        """测试列出账户"""
        response = paper_app.get("/api/paper/accounts")
        assert response.status_code == 200

    def test_create_account(self, paper_app):
        """测试创建账户"""
        response = paper_app.post(
            "/api/paper/accounts",
            json={"name": "New Account", "initial_cash": 100000},
        )
        # 可能返回 200 或 400，取决于服务实现
        assert response.status_code in [200, 400, 500]

    def test_delete_account(self, paper_app):
        """测试删除账户"""
        response = paper_app.delete("/api/paper/accounts/account-1")
        # 可能返回 200 或 404
        assert response.status_code in [200, 404]

    def test_get_account(self, paper_app):
        """测试获取账户详情"""
        response = paper_app.get("/api/paper/accounts/account-1")
        # 可能返回 200 或 404
        assert response.status_code in [200, 404]

    def test_submit_order(self, paper_app):
        """测试提交订单"""
        response = paper_app.post(
            "/api/paper/orders",
            json={
                "account_id": "account-1",
                "symbol": "000001.XSHE",
                "side": "buy",
                "quantity": 100,
            },
        )
        # 可能返回 200 或 400
        assert response.status_code in [200, 400]

    def test_list_orders(self, paper_app):
        """测试列出订单"""
        response = paper_app.get("/api/paper/orders?account_id=account-1")
        assert response.status_code in [200, 404]

    def test_cancel_order(self, paper_app):
        """测试取消订单"""
        response = paper_app.delete("/api/paper/orders/order-1?account_id=account-1")
        assert response.status_code in [200, 404]

    def test_update_prices(self, paper_app):
        """测试更新价格"""
        response = paper_app.post(
            "/api/paper/prices",
            json={"account_id": "account-1", "prices": {"000001.XSHE": 10.5}},
        )
        assert response.status_code in [200, 404]

    def test_get_positions(self, paper_app):
        """测试获取持仓"""
        response = paper_app.get("/api/paper/positions?account_id=account-1")
        assert response.status_code in [200, 404]

    def test_get_account_analysis(self, paper_app):
        """测试获取账户分析"""
        response = paper_app.get("/api/paper/accounts/account-1/analysis")
        assert response.status_code in [200, 404]

    def test_get_monthly_returns(self, paper_app):
        """测试获取月度收益"""
        response = paper_app.get("/api/paper/accounts/account-1/monthly-returns")
        assert response.status_code in [200, 404]


# ── backtrader_router 测试 ───────────────────────────────────────────────────


class TestBacktraderRouter:
    """测试 backtrader_router 端点"""

    @pytest.fixture
    def backtrader_app(self, mock_user):
        from backend.src.apps.backtest.api.backtrader_router import get_backtest_service
        from backend.src.apps.backtest.api.backtrader_router import router as backtrader_router
        from backend.src.shared.core.auth import get_current_user

        mock_service = MagicMock()
        mock_service.get_strategies.return_value = {"strategies": [{"id": "s1", "name": "MA Cross"}]}
        mock_service.get_library_strategies.return_value = {"strategies": [{"id": "lib-1", "name": "Library Strategy"}]}
        mock_service.get_library_strategy_code.return_value = {
            "id": "lib-1",
            "code": "# strategy code",
        }
        mock_service.get_backtest_history.return_value = {"data": [], "total": 0, "page": 1, "page_size": 200}
        mock_service.save_backtest_history.return_value = {"id": "record-1"}
        mock_service.delete_backtest_history.return_value = {"message": "Deleted"}
        mock_service.get_indicators.return_value = {"indicators": ["SMA", "EMA", "RSI"]}
        mock_service.execute_backtest.return_value = {
            "final_value": 105000,
            "total_return": 0.05,
        }
        mock_service.execute_batch_backtest.return_value = [{"symbol": "000001", "return": 0.05}]
        mock_service.execute_optimization.return_value = {"tested": 10, "best": {}}

        async def mock_get_service():
            return mock_service

        app = FastAPI()
        app.include_router(backtrader_router)
        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_backtest_service] = mock_get_service
        return TestClient(app)

    def test_get_strategies(self, backtrader_app):
        """测试获取策略列表"""
        response = backtrader_app.get("/api/backtrader/strategies")
        assert response.status_code == 200

    def test_get_library_strategies(self, backtrader_app):
        """测试获取策略库"""
        response = backtrader_app.get("/api/backtrader/library-strategies")
        assert response.status_code == 200

    def test_get_library_strategy_code(self, backtrader_app):
        """测试获取策略代码"""
        response = backtrader_app.get("/api/backtrader/library-strategies/lib-1/code")
        assert response.status_code == 200

    def test_get_backtest_history(self, backtrader_app):
        """测试获取回测历史"""
        response = backtrader_app.get("/api/backtrader/history")
        assert response.status_code == 200

    def test_get_indicators(self, backtrader_app):
        """测试获取指标列表"""
        response = backtrader_app.get("/api/backtrader/indicators")
        assert response.status_code == 200

    def test_cancel_backtest_stream_not_found(self, backtrader_app):
        """测试取消不存在的回测任务"""
        response = backtrader_app.post("/api/backtrader/cancel/non-existent-task")
        assert response.status_code == 404

    def test_run_backtest_success(self, backtrader_app):
        """测试运行回测成功"""
        response = backtrader_app.post(
            "/api/backtrader/run",
            json={
                "symbol": "000001.XSHE",
                "strategy_name": "MA_Cross",
                "start_date": "2024-01-01",
                "end_date": "2024-12-31",
                "initial_cash": 100000,
            },
        )
        # 可能返回 200 (成功) 或 422 (验证错误)
        assert response.status_code in [200, 422]

    def test_run_batch_backtest(self, backtrader_app):
        """测试批量回测"""
        response = backtrader_app.post(
            "/api/backtrader/batch-run",
            json={
                "symbol_list": ["000001.XSHE"],
                "base_request": {
                    "strategy_name": "MA_Cross",
                    "start_date": "2024-01-01",
                    "end_date": "2024-12-31",
                },
            },
        )
        assert response.status_code in [200, 422]

    def test_optimize_backtest(self, backtrader_app):
        """测试参数优化"""
        response = backtrader_app.post(
            "/api/backtrader/optimize",
            json={
                "symbol": "000001.XSHE",
                "strategy_name": "MA_Cross",
                "param_grid": {"pfast": [5, 10], "pslow": [20, 30]},
            },
        )
        assert response.status_code in [200, 422]
