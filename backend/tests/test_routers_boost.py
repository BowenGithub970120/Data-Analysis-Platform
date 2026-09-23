"""
test_routers_boost.py — 综合路由覆盖率提升测试

# ============================================================================
# TODO(P2): 此文件超过 1000 行，建议拆分为多个独立测试文件
#   拆分建议：按 TestClass 或功能模块拆分为独立文件
#   例如：test_xxx_part1.py, test_xxx_part2.py 或 test_xxx_feature_a.py
#   拆分后删除此注释。
# ============================================================================
===============================================
覆盖模块:
  - backend/routers/quant/   (comparison, paper_trade, backtrader, strategy, factor, strategy_version)
  - backend/routers/market/  (market_data_v2, realtime, market_insight)
  - backend/src/apps/market_data/api/beef/    (article_crawler, crawl, monitor, backtrader_execution helpers)

策略:
  - comparison_router / realtime_router: 内存存储，直接通过 TestClient 测试
  - paper_trade_router: mock svc 模块级函数
  - strategy/factor/backtrader/market_data_v2/market_insight routers:
    通过 app.dependency_overrides 注入 mock 服务
  - beef routers (console, crawl, monitor): mock DB 辅助函数
  - backtrader_execution: 纯函数单元测试 + mock 外部依赖
"""

import logging
from unittest.mock import MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import backend.src.apps.market_insight.api.routers.market_insight_router as _mir_mod

_mir_mod.logger = logging.getLogger("market_insight_router")

# ── 通用 fixture ──────────────────────────────────────────────────────────────


@pytest.fixture
def mock_user():
    return {"sub": "test-user-123", "email": "test@example.com", "role": "user"}


def _make_app(router, mock_user=None):
    """创建带 auth mock 的 FastAPI 测试应用"""
    from backend.src.shared.core.auth import get_current_user

    app = FastAPI()
    app.include_router(router)

    async def fake_user():
        return mock_user or {"sub": "u1", "role": "user"}

    app.dependency_overrides[get_current_user] = fake_user
    return app, TestClient(app)


# ── beef_crawler sys.modules mock fixture ─────────────────────────────────────


@pytest.fixture
def mock_beef_crawler_modules():
    """Inject mock beef_crawler modules for lazy-import routers."""
    import sys as _sys
    import types as _types

    saved = {}
    modules_to_mock = {
        "backend.src.apps.beef_crawler.schedulers": _types.ModuleType("backend.src.apps.beef_crawler.schedulers"),
        "backend.src.apps.beef_crawler.schedulers.article_scheduler": _types.ModuleType(
            "backend.src.apps.beef_crawler.schedulers.article_scheduler"
        ),
    }

    sched_mod = modules_to_mock["backend.src.apps.beef_crawler.schedulers.article_scheduler"]
    sched_mod.start_scheduler = MagicMock()
    sched_mod.trigger_manual = MagicMock(return_value={"triggered": True})
    sched_mod.stop_crawl = MagicMock(return_value={"stopped": True})
    sched_mod.get_status = MagicMock(return_value={"running": False})

    modules_to_mock["backend.src.apps.beef_crawler.schedulers"].article_scheduler = sched_mod

    for name, mod in modules_to_mock.items():
        if name in _sys.modules:
            saved[name] = _sys.modules[name]
        _sys.modules[name] = mod
    yield modules_to_mock
    for name in modules_to_mock:
        if name in saved:
            _sys.modules[name] = saved[name]
        else:
            _sys.modules.pop(name, None)


# ═══════════════════════════════════════════════════════════════════════════════
# comparison_router 测试 (内存存储，可直接测试)
# ═══════════════════════════════════════════════════════════════════════════════


class TestComparisonRouter:
    """回测对比 API — 内存 CRUD + 4 维度数据端点

    2026-06-16: comparison_router 已从内存存储重构为 SQLAlchemy ORM。
    旧测试 fixture 依赖 _comparisons / _cmp_id_seq 已不存在。
    需要完整重写为基于 mock DB session 的测试。
    """

    @pytest.fixture(autouse=True)
    def _reset_state(self):
        pytest.skip("模块已重构为 SQLAlchemy, 测试需重写为 DB mock")

    @pytest.fixture
    def client(self, mock_user):
        from backend.src.apps.backtest.api.comparison_router import router

        _, c = _make_app(router, mock_user)
        return c

    def _create_one(self, client, name="Test"):
        return client.post(
            "/api/v1/comparison/",
            json={"name": name, "description": "d", "backtest_task_ids": ["t1"], "comparison_type": "metrics"},
        ).json()

    # ── CRUD ──

    def test_create_comparison(self, client):
        data = self._create_one(client, "MyComparison")
        assert data["name"] == "MyComparison"
        assert data["is_favorite"] is False
        assert data["user_id"] == "default"
        assert data["id"].startswith("cmp-")

    def test_create_comparison_minimal(self, client):
        resp = client.post("/api/v1/comparison/", json={"name": "Min"})
        assert resp.status_code == 200
        assert resp.json()["name"] == "Min"

    def test_create_comparison_name_too_short(self, client):
        resp = client.post("/api/v1/comparison/", json={"name": ""})
        assert resp.status_code == 422

    def test_create_comparison_name_too_long(self, client):
        resp = client.post("/api/v1/comparison/", json={"name": "x" * 201})
        assert resp.status_code == 422

    def test_list_comparisons_empty(self, client):
        resp = client.get("/api/v1/comparison/")
        assert resp.status_code == 200
        body = resp.json()
        assert body["total"] == 0
        assert body["items"] == []

    def test_list_comparisons_with_data(self, client):
        self._create_one(client, "A")
        self._create_one(client, "B")
        resp = client.get("/api/v1/comparison/")
        body = resp.json()
        assert body["total"] == 2

    def test_list_comparisons_pagination(self, client):
        for i in range(5):
            self._create_one(client, f"Cmp{i}")
        resp = client.get("/api/v1/comparison/?limit=2&offset=0")
        body = resp.json()
        assert body["total"] == 5
        assert len(body["items"]) == 2

    def test_get_comparison_found(self, client):
        created = self._create_one(client)
        resp = client.get(f"/api/v1/comparison/{created['id']}")
        assert resp.status_code == 200
        assert resp.json()["id"] == created["id"]

    def test_get_comparison_not_found(self, client):
        resp = client.get("/api/v1/comparison/nonexistent")
        assert resp.status_code == 404

    def test_update_comparison(self, client):
        created = self._create_one(client)
        resp = client.put(
            f"/api/v1/comparison/{created['id']}",
            json={"name": "Updated Name", "description": "new desc"},
        )
        assert resp.status_code == 200
        assert resp.json()["name"] == "Updated Name"
        assert resp.json()["description"] == "new desc"

    def test_update_comparison_not_found(self, client):
        resp = client.put("/api/v1/comparison/nonexistent", json={"name": "X"})
        assert resp.status_code == 404

    def test_update_comparison_toggle_favorite(self, client):
        created = self._create_one(client)
        resp = client.put(f"/api/v1/comparison/{created['id']}", json={"is_favorite": True})
        assert resp.json()["is_favorite"] is True

    def test_delete_comparison(self, client):
        created = self._create_one(client)
        resp = client.delete(f"/api/v1/comparison/{created['id']}")
        assert resp.status_code == 200
        assert resp.json()["message"] == "Comparison deleted successfully"
        # 确认已删除
        resp2 = client.get(f"/api/v1/comparison/{created['id']}")
        assert resp2.status_code == 404

    def test_delete_comparison_not_found(self, client):
        resp = client.delete("/api/v1/comparison/nonexistent")
        assert resp.status_code == 404

    def test_toggle_favorite(self, client):
        created = self._create_one(client)
        # 第一次 toggle
        resp = client.post(f"/api/v1/comparison/{created['id']}/toggle-favorite")
        assert resp.status_code == 200
        assert resp.json()["is_favorite"] is True
        # 第二次 toggle
        resp2 = client.post(f"/api/v1/comparison/{created['id']}/toggle-favorite")
        assert resp2.json()["is_favorite"] is False

    def test_toggle_favorite_not_found(self, client):
        resp = client.post("/api/v1/comparison/nonexistent/toggle-favorite")
        assert resp.status_code == 404

    # ── 4 维度数据端点 ──

    def test_get_metrics_comparison(self, client):
        created = self._create_one(client)
        resp = client.get(f"/api/v1/comparison/{created['id']}/metrics")
        assert resp.status_code == 200
        body = resp.json()
        assert "comparison_id" in body
        assert "metrics_comparison" in body

    def test_get_equity_comparison(self, client):
        created = self._create_one(client)
        resp = client.get(f"/api/v1/comparison/{created['id']}/equity")
        assert resp.status_code == 200

    def test_get_trades_comparison(self, client):
        created = self._create_one(client)
        resp = client.get(f"/api/v1/comparison/{created['id']}/trades")
        assert resp.status_code == 200

    def test_get_drawdown_comparison(self, client):
        created = self._create_one(client)
        resp = client.get(f"/api/v1/comparison/{created['id']}/drawdown")
        assert resp.status_code == 200

    def test_data_endpoints_not_found(self, client):
        for ep in ["/metrics", "/equity", "/trades", "/drawdown"]:
            resp = client.get(f"/api/v1/comparison/nonexistent{ep}")
            assert resp.status_code == 404

    def test_sync_data(self, client):
        created = self._create_one(client)
        resp = client.put(
            f"/api/v1/comparison/{created['id']}/sync-data",
            json={
                "metrics_comparison": {"sharpe": [1.5, 2.0]},
                "equity_comparison": {"series": []},
            },
        )
        assert resp.status_code == 200
        assert resp.json()["message"] == "Comparison data synced"

    def test_sync_data_not_found(self, client):
        resp = client.put("/api/v1/comparison/nonexistent/sync-data", json={})
        assert resp.status_code == 404

    def test_sync_data_empty_body(self, client):
        created = self._create_one(client)
        resp = client.put(f"/api/v1/comparison/{created['id']}/sync-data")
        assert resp.status_code == 200


# ═══════════════════════════════════════════════════════════════════════════════
# realtime_router 测试 (内存存储，可直接测试)
# ═══════════════════════════════════════════════════════════════════════════════


class TestRealtimeRouter:
    """实时行情 API — 订阅/取消/批量/历史"""

    @pytest.fixture(autouse=True)
    def _reset_state(self):
        import backend.src.apps.market_data.api.realtime_controller as mod

        mod._subscriptions.clear()

    @pytest.fixture
    def client(self, mock_user):
        from backend.src.apps.market_data.api.realtime_controller import router

        _, c = _make_app(router, mock_user)
        return c

    def test_subscribe_ticks(self, client):
        resp = client.post(
            "/api/v1/realtime/ticks/subscribe",
            json={"broker_id": "default", "symbols": ["BTC/USDT", "AAPL"]},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "subscribed"
        assert body["symbols"] == ["BTC/USDT", "AAPL"]

    def test_subscribe_ticks_minimal(self, client):
        resp = client.post("/api/v1/realtime/ticks/subscribe", json={"symbols": ["000001.SH"]})
        assert resp.status_code == 200

    def test_subscribe_ticks_empty_symbols(self, client):
        resp = client.post("/api/v1/realtime/ticks/subscribe", json={"symbols": []})
        assert resp.status_code == 422

    def test_unsubscribe_ticks(self, client):
        # 先订阅
        client.post("/api/v1/realtime/ticks/subscribe", json={"symbols": ["ETH/USDT"]})
        # 再取消
        resp = client.post(
            "/api/v1/realtime/ticks/unsubscribe",
            json={"broker_id": "default", "symbols": ["ETH/USDT"]},
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "unsubscribed"

    def test_get_ticks_single_symbol(self, client):
        resp = client.get("/api/v1/realtime/ticks?symbol=BTC/USDT")
        assert resp.status_code == 200
        body = resp.json()
        assert "tick" in body
        assert body["tick"]["symbol"] == "BTC/USDT"

    def test_get_ticks_all_subscribed(self, client):
        client.post("/api/v1/realtime/ticks/subscribe", json={"symbols": ["AAPL", "600519.SH"]})
        resp = client.get("/api/v1/realtime/ticks")
        assert resp.status_code == 200
        body = resp.json()
        assert "ticks" in body
        assert body["count"] == 2

    def test_get_ticks_no_subscriptions(self, client):
        resp = client.get("/api/v1/realtime/ticks")
        assert resp.status_code == 200
        assert resp.json()["ticks"] == {}
        assert resp.json()["count"] == 0

    def test_get_ticks_batch(self, client):
        resp = client.get("/api/v1/realtime/ticks/batch?symbols=BTC/USDT,ETH/USDT,000001.SH")
        assert resp.status_code == 200
        body = resp.json()
        assert len(body["ticks"]) == 3

    def test_get_ticks_batch_missing_symbols(self, client):
        resp = client.get("/api/v1/realtime/ticks/batch")
        assert resp.status_code == 422  # symbols is required

    def test_get_historical_ticks(self, client):
        resp = client.get(
            "/api/v1/realtime/ticks/historical",
            params={"symbol": "BTC/USDT", "start_date": "2025-01-01", "end_date": "2025-01-10", "frequency": "1d"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["symbol"] == "BTC/USDT"
        assert body["frequency"] == "1d"
        assert len(body["ticks"]) > 0

    def test_get_historical_ticks_invalid_date(self, client):
        resp = client.get(
            "/api/v1/realtime/ticks/historical",
            params={"symbol": "BTC/USDT", "start_date": "not-a-date", "end_date": "2025-01-10"},
        )
        assert resp.status_code == 400

    def test_get_historical_ticks_1h_frequency(self, client):
        resp = client.get(
            "/api/v1/realtime/ticks/historical",
            params={"symbol": "AAPL", "start_date": "2025-03-01", "end_date": "2025-03-02", "frequency": "1h"},
        )
        assert resp.status_code == 200


# ═══════════════════════════════════════════════════════════════════════════════
# paper_trade_router 测试 (mock svc 模块)
# ═══════════════════════════════════════════════════════════════════════════════


class TestPaperTradeRouter:
    """模拟交易 API — mock paper_trade_service"""

    @pytest.fixture
    def client(self, mock_user):
        from backend.src.apps.trading.api.paper_trade_router import router

        _, c = _make_app(router, mock_user)
        return c

    @pytest.fixture
    def mock_svc(self):
        with patch("backend.src.apps.trading.api.paper_trade_router.svc") as m:
            yield m

    def test_list_accounts(self, client, mock_svc):
        mock_svc.list_accounts.return_value = [{"id": "a1", "name": "Test"}]
        resp = client.get("/api/v1/paper/accounts")
        assert resp.status_code == 200
        assert resp.json()["data"] == [{"id": "a1", "name": "Test"}]

    def test_create_account_success(self, client, mock_svc):
        mock_svc.create_account.return_value = {"id": "a1", "name": "模拟账户", "initial_cash": 100000}
        resp = client.post(
            "/api/v1/paper/accounts",
            json={"name": "模拟账户", "initial_cash": 100000},
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["id"] == "a1"

    def test_create_account_value_error(self, client, mock_svc):
        mock_svc.create_account.side_effect = ValueError("余额不足")
        resp = client.post("/api/v1/paper/accounts", json={"name": "Test", "initial_cash": 100000})
        assert resp.status_code == 400

    def test_create_account_invalid_cash(self, client, mock_svc):
        resp = client.post("/api/v1/paper/accounts", json={"name": "Test", "initial_cash": -100})
        assert resp.status_code == 422

    def test_delete_account_success(self, client, mock_svc):
        mock_svc.delete_account.return_value = True
        resp = client.delete("/api/v1/paper/accounts/a1")
        assert resp.status_code == 200
        assert resp.json()["data"] is True

    def test_delete_account_not_found(self, client, mock_svc):
        mock_svc.delete_account.side_effect = ValueError("账户不存在")
        resp = client.delete("/api/v1/paper/accounts/nonexistent")
        assert resp.status_code == 404

    def test_submit_order_success(self, client, mock_svc):
        mock_svc.submit_order.return_value = {"id": "o1", "status": "filled"}
        resp = client.post(
            "/api/v1/paper/orders",
            json={"account_id": "a1", "symbol": "600519.SH", "side": "buy", "order_type": "market", "quantity": 100},
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["id"] == "o1"

    def test_submit_order_invalid_quantity(self, client, mock_svc):
        resp = client.post(
            "/api/v1/paper/orders",
            json={"account_id": "a1", "symbol": "600519.SH", "side": "buy", "quantity": -1},
        )
        assert resp.status_code == 422

    def test_submit_order_value_error(self, client, mock_svc):
        mock_svc.submit_order.side_effect = ValueError("账户不存在")
        resp = client.post(
            "/api/v1/paper/orders",
            json={"account_id": "a1", "symbol": "600519.SH", "side": "buy", "quantity": 100},
        )
        assert resp.status_code == 400

    def test_get_account_success(self, client, mock_svc):
        mock_svc.get_account_detail.return_value = {"id": "a1", "cash": 50000}
        resp = client.get("/api/v1/paper/accounts/a1")
        assert resp.status_code == 200

    def test_get_account_not_found(self, client, mock_svc):
        mock_svc.get_account_detail.side_effect = ValueError("不存在")
        resp = client.get("/api/v1/paper/accounts/nope")
        assert resp.status_code == 404

    def test_list_orders_success(self, client, mock_svc):
        mock_svc.list_orders.return_value = [{"id": "o1"}]
        resp = client.get("/api/v1/paper/orders?account_id=a1")
        assert resp.status_code == 200

    def test_list_orders_with_status_filter(self, client, mock_svc):
        mock_svc.list_orders.return_value = []
        resp = client.get("/api/v1/paper/orders?account_id=a1&status=filled")
        assert resp.status_code == 200

    def test_update_prices_success(self, client, mock_svc):
        mock_svc.update_prices.return_value = {"updated": 2}
        resp = client.post(
            "/api/v1/paper/prices",
            json={"account_id": "a1", "prices": {"600519.SH": 1700.0, "AAPL": 180.0}},
        )
        assert resp.status_code == 200

    def test_cancel_order_success(self, client, mock_svc):
        mock_svc.cancel_order.return_value = True
        resp = client.delete("/api/v1/paper/orders/o1?account_id=a1")
        assert resp.status_code == 200

    def test_cancel_order_not_found(self, client, mock_svc):
        mock_svc.cancel_order.side_effect = ValueError("订单不存在")
        resp = client.delete("/api/v1/paper/orders/o1?account_id=a1")
        assert resp.status_code == 404

    def test_get_positions_success(self, client, mock_svc):
        mock_svc.get_positions.return_value = [{"symbol": "600519.SH", "quantity": 100}]
        resp = client.get("/api/v1/paper/positions?account_id=a1")
        assert resp.status_code == 200

    def test_get_account_analysis_success(self, client, mock_svc):
        mock_svc.get_account_analysis.return_value = {"total_return": 0.15}
        resp = client.get("/api/v1/paper/accounts/a1/analysis")
        assert resp.status_code == 200

    def test_get_monthly_returns_success(self, client, mock_svc):
        mock_svc.get_monthly_returns.return_value = [{"month": "2025-01", "return": 0.05}]
        resp = client.get("/api/v1/paper/accounts/a1/monthly-returns")
        assert resp.status_code == 200


# ═══════════════════════════════════════════════════════════════════════════════
# strategy_router 测试 (mock StrategyService via dependency_overrides)
# ═══════════════════════════════════════════════════════════════════════════════


class TestStrategyRouter:
    """策略管理 API — mock StrategyService"""

    @pytest.fixture
    def client(self, mock_user):
        from backend.src.apps.strategies.api.strategy_router import router
        from backend.src.apps.strategies.infrastructure.strategy_service import get_strategy_service

        mock_instance = MagicMock()
        app, c = _make_app(router, mock_user)
        app.dependency_overrides[get_strategy_service] = lambda: mock_instance
        return c, mock_instance

    def test_get_registry(self, client):
        c, svc = client
        svc.get_strategy_registry.return_value = [{"id": "s1", "name": "MA Cross"}]
        resp = c.get("/api/v1/strategy/registry")
        assert resp.status_code == 200

    def test_get_registry_with_category(self, client):
        c, svc = client
        svc.get_strategy_registry.return_value = []
        resp = c.get("/api/v1/strategy/registry?category=trend")
        assert resp.status_code == 200
        svc.get_strategy_registry.assert_called_once_with("trend", None, None)

    def test_list_bridge_library(self, client):
        c, svc = client
        svc.get_bridge_library_strategies.return_value = []
        resp = c.get("/api/v1/strategy/bridge/library")
        assert resp.status_code == 200

    def test_list_strategies(self, client):
        c, svc = client
        svc.list_strategies.return_value = {"items": [], "total": 0}
        resp = c.get("/api/v1/strategy/list?limit=10&offset=0")
        assert resp.status_code == 200

    def test_get_bridge_library_strategy(self, client):
        c, svc = client
        svc.get_bridge_library_strategy.return_value = {"id": "s1"}
        resp = c.get("/api/v1/strategy/bridge/library/s1")
        assert resp.status_code == 200

    def test_create_strategy(self, client):
        c, svc = client
        svc.create_strategy.return_value = {"id": "s1", "name": "New"}
        resp = c.post("/api/v1/strategy", json={"name": "New Strategy", "strategy_type": "stock"})
        assert resp.status_code == 200

    def test_get_strategy(self, client):
        c, svc = client
        svc.get_strategy.return_value = {"id": "s1"}
        resp = c.get("/api/v1/strategy/s1")
        assert resp.status_code == 200

    def test_update_strategy(self, client):
        c, svc = client
        svc.update_strategy.return_value = {"id": "s1", "updated": True}
        resp = c.put("/api/v1/strategy/s1", json={"name": "Updated"})
        assert resp.status_code == 200

    def test_delete_strategy(self, client):
        c, svc = client
        svc.delete_strategy.return_value = {"deleted": True}
        resp = c.delete("/api/v1/strategy/s1")
        assert resp.status_code == 200

    def test_list_versions(self, client):
        c, svc = client
        svc.list_versions.return_value = []
        resp = c.get("/api/v1/strategy/s1/versions")
        assert resp.status_code == 200

    def test_save_version(self, client):
        c, svc = client
        svc.save_version.return_value = {"id": "v1"}
        resp = c.post("/api/v1/strategy/s1/versions", json={"version_name": "v0.1", "code": "def run(): pass"})
        assert resp.status_code == 200

    def test_rollback_version(self, client):
        c, svc = client
        svc.rollback_version.return_value = {"success": True}
        resp = c.post("/api/v1/strategy/s1/rollback", json={"version_id": "v1"})
        assert resp.status_code == 200

    def test_get_version_code(self, client):
        c, svc = client
        svc.get_version_code.return_value = {"code": "print('hello')"}
        resp = c.get("/api/v1/strategy/s1/versions/v1/code")
        assert resp.status_code == 200

    def test_delete_version(self, client):
        c, svc = client
        svc.delete_version.return_value = {"deleted": True}
        resp = c.delete("/api/v1/strategy/s1/versions/v1")
        assert resp.status_code == 200

    def test_compare_versions(self, client):
        c, svc = client
        svc.compare_versions.return_value = {"diff": []}
        resp = c.post("/api/v1/strategy/s1/versions/compare", json={"from_version_id": "v1", "to_version_id": "v2"})
        assert resp.status_code == 200


# ═══════════════════════════════════════════════════════════════════════════════
# strategy_version_router 测试
# ═══════════════════════════════════════════════════════════════════════════════


class TestStrategyVersionRouter:
    """策略版本兼容路由"""

    def test_health_check(self):
        from backend.src.apps.strategies.api.strategy_version_router import router

        app = FastAPI()
        app.include_router(router)
        client = TestClient(app)
        resp = client.get("/api/v1/strategy-version/health")
        assert resp.status_code == 200
        assert resp.json()["success"] is True


# ═══════════════════════════════════════════════════════════════════════════════
# factor_router 测试 (mock FactorService via dependency_overrides)
# ═══════════════════════════════════════════════════════════════════════════════


class TestFactorRouter:
    """因子分析 API — mock FactorService"""

    @pytest.fixture
    def client(self, mock_user):
        from backend.src.apps.strategies.api.factor_router import router
        from backend.src.apps.strategies.infrastructure.factor_service import get_factor_service

        mock_instance = MagicMock()
        app, c = _make_app(router, mock_user)
        app.dependency_overrides[get_factor_service] = lambda: mock_instance
        return c, mock_instance

    def test_get_catalog_success(self, client):
        c, svc = client
        svc.get_factor_catalog.return_value = {"factors": ["momentum", "value"]}
        resp = c.get("/api/v1/factor/catalog")
        assert resp.status_code == 200

    def test_get_catalog_service_error(self, client):
        c, svc = client
        svc.get_factor_catalog.side_effect = RuntimeError("DB error")
        resp = c.get("/api/v1/factor/catalog")
        assert resp.status_code == 500

    def test_get_status(self, client):
        c, svc = client
        svc.get_engine_status.return_value = {"available": True, "version": "0.3.0"}
        resp = c.get("/api/v1/factor/status")
        assert resp.status_code == 200

    def test_get_demo_data(self, client):
        c, svc = client
        svc.get_demo_data.return_value = {"n_prices": 5000, "n_assets": 20}
        resp = c.get("/api/v1/factor/demo?n_assets=10&n_dates=100")
        assert resp.status_code == 200
        body = resp.json()
        assert body["data"]["n_prices"] == 5000

    def test_get_demo_service_error(self, client):
        c, svc = client
        svc.get_demo_data.side_effect = RuntimeError("fail")
        resp = c.get("/api/v1/factor/demo")
        assert resp.status_code == 500

    def test_get_demo_http_exception_reraised(self, client):
        c, svc = client
        from fastapi import HTTPException

        svc.get_demo_data.side_effect = HTTPException(status_code=422, detail="bad params")
        resp = c.get("/api/v1/factor/demo")
        assert resp.status_code == 422

    def test_real_factor_series_success(self, client):
        c, svc = client
        svc.run_real_factor_series.return_value = {"symbols": ["AAPL", "MSFT"], "n_dates": 250}
        resp = c.post(
            "/api/v1/factor/real-factor-series",
            json={
                "symbols": ["AAPL", "MSFT"],
                "factor_name": "momentum",
                "period": "1d",
                "count": 250,
                "source": "akshare",
            },
        )
        assert resp.status_code == 200

    def test_real_factor_series_value_error(self, client):
        c, svc = client
        svc.run_real_factor_series.side_effect = ValueError("invalid symbol")
        resp = c.post(
            "/api/v1/factor/real-factor-series",
            json={"symbols": ["BAD"], "factor_name": "m", "period": "daily", "count": 10, "source": "akshare"},
        )
        assert resp.status_code == 422

    def test_tear_sheet_success(self, client):
        c, svc = client
        svc.run_tear_sheet.return_value = {"ic": 0.05, "returns": []}
        resp = c.post(
            "/api/v1/factor/tear-sheet",
            json={
                "prices": [{"date": "2025-01-01", "asset": "AAPL", "close": 150}],
                "factors": [{"date": "2025-01-01", "asset": "AAPL", "factor": 0.5}],
            },
        )
        assert resp.status_code == 200

    def test_single_factor_success(self, client):
        c, svc = client
        svc.run_single_tear_sheet.return_value = {"n_peers": 19, "ic": 0.03}
        resp = c.post(
            "/api/v1/factor/single",
            json={"symbol": "600519.SH", "factor_name": "momentum", "period": "daily", "count": 250},
        )
        assert resp.status_code == 200

    def test_single_factor_value_error(self, client):
        c, svc = client
        svc.run_single_tear_sheet.side_effect = ValueError("bad param")
        resp = c.post(
            "/api/v1/factor/single",
            json={"symbol": "BAD", "factor_name": "m", "period": "daily", "count": 10},
        )
        assert resp.status_code == 422

    def test_multi_factor_success(self, client):
        c, svc = client
        svc.run_multi_factor_analysis.return_value = {"method": "equal_weight", "ic": 0.06}
        resp = c.post(
            "/api/v1/factor/multi-factor",
            json={
                "prices": [{"date": "2025-01-01", "asset": "AAPL", "close": 150}],
                "factors": [
                    {"name": "m1", "factors": [{"date": "2025-01-01", "asset": "AAPL", "factor": 0.5}]},
                    {"name": "m2", "factors": [{"date": "2025-01-01", "asset": "AAPL", "factor": 0.3}]},
                ],
            },
        )
        assert resp.status_code == 200

    def test_multi_factor_runtime_error(self, client):
        c, svc = client
        svc.run_multi_factor_analysis.side_effect = RuntimeError("analysis failed")
        resp = c.post(
            "/api/v1/factor/multi-factor",
            json={
                "prices": [{"date": "2025-01-01", "asset": "AAPL", "close": 150}],
                "factors": [
                    {"name": "m1", "factors": [{"date": "2025-01-01", "asset": "AAPL", "factor": 0.5}]},
                    {"name": "m2", "factors": [{"date": "2025-01-01", "asset": "AAPL", "factor": 0.3}]},
                ],
            },
        )
        assert resp.status_code == 422

    def test_correlation_success(self, client):
        c, svc = client
        svc.run_correlation_analysis.return_value = {"factor_ids": ["m1", "m2"], "sample_size": 100}
        resp = c.post(
            "/api/v1/factor/correlation",
            json={
                "factors": [
                    {"name": "m1", "factors": [{"date": "2025-01-01", "asset": "AAPL", "factor": 0.5}]},
                    {"name": "m2", "factors": [{"date": "2025-01-01", "asset": "AAPL", "factor": 0.3}]},
                ]
            },
        )
        assert resp.status_code == 200

    def test_export_pdf_success(self, client):
        c, svc = client
        svc.export_factor_pdf.return_value = {"file_path": "/tmp/report.pdf"}
        resp = c.post(
            "/api/v1/factor/export/pdf",
            json={
                "factor_name": "momentum",
                "symbol": "600519.SH",
                "period": "daily",
                "ic_stats": {},
                "factor_stats": [],
                "ic_series": [],
            },
        )
        assert resp.status_code == 200

    def test_analyze_unified_single(self, client):
        c, svc = client
        svc.run_single_tear_sheet.return_value = {"n_peers": 10, "ic": 0.04}
        resp = c.post(
            "/api/v1/factor/analyze",
            json={"mode": "single", "symbol": "AAPL", "factor_name": "momentum"},
        )
        assert resp.status_code == 200

    def test_analyze_unified_multi(self, client):
        c, svc = client
        svc.run_multi_factor_analysis.return_value = {"method": "equal_weight"}
        resp = c.post(
            "/api/v1/factor/analyze",
            json={
                "mode": "multi",
                "prices": [{"date": "2025-01-01", "asset": "AAPL", "close": 150}],
                "factors": [
                    {"name": "m1", "factors": [{"date": "2025-01-01", "asset": "AAPL", "factor": 0.5}]},
                    {"name": "m2", "factors": [{"date": "2025-01-01", "asset": "AAPL", "factor": 0.3}]},
                ],
            },
        )
        assert resp.status_code == 200

    def test_analyze_unified_correlation(self, client):
        c, svc = client
        svc.run_correlation_analysis.return_value = {"factor_ids": ["m1"], "sample_size": 50}
        resp = c.post(
            "/api/v1/factor/analyze",
            json={
                "mode": "correlation",
                "factors": [
                    {"name": "m1", "factors": [{"date": "2025-01-01", "asset": "AAPL", "factor": 0.5}]},
                    {"name": "m2", "factors": [{"date": "2025-01-01", "asset": "AAPL", "factor": 0.3}]},
                ],
            },
        )
        assert resp.status_code == 200

    def test_analyze_unified_invalid_mode(self, client):
        c, svc = client
        # Pydantic validates the Literal["single","multi","correlation"] first => 422
        resp = c.post(
            "/api/v1/factor/analyze",
            json={"mode": "invalid"},
        )
        assert resp.status_code == 422

    def test_analyze_unified_missing_params(self, client):
        c, svc = client
        # mode=single but missing symbol
        resp = c.post(
            "/api/v1/factor/analyze",
            json={"mode": "single", "factor_name": "momentum"},
        )
        assert resp.status_code == 400


# ═══════════════════════════════════════════════════════════════════════════════
# backtrader_router 测试 (mock BacktestService via dependency_overrides)
# ═══════════════════════════════════════════════════════════════════════════════


class TestBacktraderRouter:
    """回测 API — mock BacktestService"""

    @pytest.fixture
    def client(self, mock_user):
        from backend.src.apps.backtest.api.backtrader_router import router
        from backend.src.apps.backtest.infrastructure.backtest_service import get_backtest_service

        mock_instance = MagicMock()
        app, c = _make_app(router, mock_user)
        app.dependency_overrides[get_backtest_service] = lambda: mock_instance
        return c, mock_instance

    def test_get_strategies(self, client):
        c, svc = client
        svc.get_strategies.return_value = [{"id": "s1", "name": "MA Cross"}]
        resp = c.get("/api/v1/backtrader/strategies")
        assert resp.status_code == 200

    def test_get_library_strategies(self, client):
        c, svc = client
        svc.get_library_strategies.return_value = []
        resp = c.get("/api/v1/backtrader/library-strategies?category=trend")
        assert resp.status_code == 200
        svc.get_library_strategies.assert_called_once_with(category="trend", keyword=None)

    def test_get_backtest_history(self, client):
        c, svc = client
        svc.get_backtest_history.return_value = {
            "data": {
                "list": [{"id": "h1", "strategy_id": "s1", "symbol": "600519.SH", "created_at": "2024-01-01"}],
                "total": 1,
            },
        }
        resp = c.get("/api/v1/backtrader/history")
        assert resp.status_code == 200
        body = resp.json()
        assert body["total"] == 1
        assert len(body["data"]) == 1

    def test_get_backtest_history_empty(self, client):
        c, svc = client
        svc.get_backtest_history.return_value = {"data": {"list": [], "total": 0}}
        resp = c.get("/api/v1/backtrader/history")
        assert resp.status_code == 200
        assert resp.json()["total"] == 0

    def test_get_backtest_history_with_filters(self, client):
        c, svc = client
        svc.get_backtest_history.return_value = {"data": {"list": [], "total": 0}}
        resp = c.get("/api/v1/backtrader/history?strategy_id=s1&stock_code=600519&limit=50&offset=10")
        assert resp.status_code == 200

    def test_save_backtest_history(self, client):
        c, svc = client
        svc.save_backtest_history.return_value = {"id": "h1"}
        resp = c.post(
            "/api/v1/backtrader/history",
            json={
                "id": "h1",
                "strategyName": "SMA_Cross",
                "strategyType": "trend",
                "assetType": "stock",
                "stockCode": "600519.SH",
                "stockName": "贵州茅台",
                "startDate": "2024-01-01",
                "endDate": "2024-12-31",
            },
        )
        assert resp.status_code == 200

    def test_get_library_strategy_code_success(self, client):
        c, svc = client
        svc.get_library_strategy_code.return_value = {"code": "class Strategy: pass", "status": None}
        resp = c.get("/api/v1/backtrader/library-strategies/s1/code")
        assert resp.status_code == 200

    def test_get_library_strategy_code_error(self, client):
        c, svc = client
        svc.get_library_strategy_code.return_value = {"error": "Not found", "status": 404}
        resp = c.get("/api/v1/backtrader/library-strategies/bad/code")
        assert resp.status_code == 404

    def test_get_indicators(self, client):
        c, svc = client
        svc.get_indicators.return_value = [{"name": "SMA", "params": ["period"]}]
        resp = c.get("/api/v1/backtrader/indicators")
        assert resp.status_code == 200

    def test_delete_backtest_history(self, client):
        c, svc = client
        svc.delete_backtest_history.return_value = {"deleted": True}
        resp = c.delete("/api/v1/backtrader/history/h1")
        assert resp.status_code == 200

    def test_run_backtest_success(self, client):
        c, svc = client
        svc.execute_backtest.return_value = {"summary": {"sharpe_ratio": 1.5}}
        resp = c.post(
            "/api/v1/backtrader/run",
            json={
                "strategy": "SMA_Cross",
                "symbol": "600519.SH",
                "start_date": "2024-01-01",
                "end_date": "2024-12-31",
            },
        )
        assert resp.status_code == 200
        assert resp.json()["error"] is None

    def test_run_backtest_value_error(self, client):
        c, svc = client
        svc.execute_backtest.side_effect = ValueError("Invalid period")
        resp = c.post(
            "/api/v1/backtrader/run",
            json={
                "strategy": "SMA_Cross",
                "symbol": "600519.SH",
                "start_date": "2024-01-01",
                "end_date": "2024-12-31",
            },
        )
        assert resp.status_code == 200
        assert resp.json()["error"] is not None

    def test_run_backtest_exception(self, client):
        c, svc = client
        svc.execute_backtest.side_effect = RuntimeError("Engine crash")
        resp = c.post(
            "/api/v1/backtrader/run",
            json={
                "strategy": "SMA_Cross",
                "symbol": "600519.SH",
                "start_date": "2024-01-01",
                "end_date": "2024-12-31",
            },
        )
        assert resp.status_code == 200
        assert "回测失败" in resp.json()["message"]

    def test_batch_run_success(self, client):
        c, svc = client
        svc.execute_batch_backtest.return_value = [{"symbol": "AAPL", "sharpe": 1.5}]
        resp = c.post(
            "/api/v1/backtrader/batch-run",
            json={
                "symbol_list": ["AAPL", "MSFT"],
                "base_request": {
                    "strategy": "SMA_Cross",
                    "symbol": "AAPL",
                    "start_date": "2024-01-01",
                    "end_date": "2024-12-31",
                },
            },
        )
        assert resp.status_code == 200
        assert resp.json()["error"] is None

    def test_batch_run_value_error(self, client):
        c, svc = client
        svc.execute_batch_backtest.side_effect = ValueError("Bad params")
        resp = c.post(
            "/api/v1/backtrader/batch-run",
            json={
                "symbol_list": ["AAPL"],
                "base_request": {
                    "strategy": "SMA_Cross",
                    "symbol": "AAPL",
                    "start_date": "2024-01-01",
                    "end_date": "2024-12-31",
                },
            },
        )
        assert resp.status_code == 200
        assert resp.json()["error"] is not None

    def test_optimize_success(self, client):
        c, svc = client
        svc.execute_optimization.return_value = {"tested": 10, "best_params": {"fast": 5}}
        resp = c.post(
            "/api/v1/backtrader/optimize",
            json={
                "base_request": {
                    "strategy": "SMA_Cross",
                    "symbol": "600519.SH",
                    "start_date": "2024-01-01",
                    "end_date": "2024-12-31",
                },
                "param_grid": {"fast_period": [5, 10, 20]},
            },
        )
        assert resp.status_code == 200

    def test_optimize_value_error(self, client):
        c, svc = client
        svc.execute_optimization.side_effect = ValueError("Empty grid")
        resp = c.post(
            "/api/v1/backtrader/optimize",
            json={
                "base_request": {
                    "strategy": "SMA_Cross",
                    "symbol": "600519.SH",
                    "start_date": "2024-01-01",
                    "end_date": "2024-12-31",
                },
                "param_grid": {},
            },
        )
        assert resp.status_code == 200
        assert resp.json()["error"] is not None

    def test_cancel_stream_not_found(self, client):
        c, _ = client
        resp = c.post("/api/v1/backtrader/cancel/nonexistent-task")
        assert resp.status_code == 404

    def test_upload_csv_success(self, client):
        c, svc = client
        svc.upload_csv.return_value = ({"filename": "test.csv", "path": "/tmp/test.csv"}, None, None)
        resp = c.post(
            "/api/v1/backtrader/upload-csv",
            files={
                "file": ("test.csv", b"date,open,high,low,close,volume\n2024-01-01,100,101,99,100,1000", "text/csv")
            },
        )
        assert resp.status_code == 200
        assert resp.json()["error"] is None

    def test_upload_csv_too_large(self, client):
        c, svc = client
        svc.upload_csv.return_value = (None, "File too large", 413)
        big_content = b"x" * (10 * 1024 * 1024 + 1)
        resp = c.post(
            "/api/v1/backtrader/upload-csv",
            files={"file": ("big.csv", big_content, "text/csv")},
        )
        assert resp.status_code in (400, 413, 500)

    def test_upload_csv_error_from_service(self, client):
        c, svc = client
        svc.upload_csv.return_value = (None, "Invalid CSV format", 400)
        resp = c.post(
            "/api/v1/backtrader/upload-csv",
            files={"file": ("bad.csv", b"not csv", "text/csv")},
        )
        assert resp.status_code == 400


# ═══════════════════════════════════════════════════════════════════════════════
# market_data_v2_router 测试 (mock ProductService via dependency_overrides)
# ═══════════════════════════════════════════════════════════════════════════════


class TestMarketDataV2Router:
    """市场数据产品 API — mock ProductService"""

    @pytest.fixture
    def client(self, mock_user):
        from backend.src.apps.market_data.api.product_catalog_controller import (
            get_product_service,
            market_product_router,
        )

        mock_instance = MagicMock()
        app, c = _make_app(market_product_router, mock_user)
        app.dependency_overrides[get_product_service] = lambda: mock_instance
        return c, mock_instance

    def test_get_products_success(self, client):
        c, svc = client
        svc.list_products.return_value = {
            "success": True,
            "data": [{"id": 1}],
            "total": 1,
            "page": 1,
            "pageSize": 20,
            "totalPages": 1,
        }
        resp = c.get("/api/v1/market-data/products")
        assert resp.status_code == 200
        assert resp.json()["total"] == 1

    def test_get_products_service_error(self, client):
        c, svc = client
        svc.list_products.return_value = {"success": False, "error": "DB error"}
        resp = c.get("/api/v1/market-data/products")
        assert resp.status_code == 500

    def test_get_products_with_filters(self, client):
        c, svc = client
        svc.list_products.return_value = {
            "success": True,
            "data": [],
            "total": 0,
            "page": 1,
            "pageSize": 20,
            "totalPages": 0,
        }
        resp = c.get("/api/v1/market-data/products?keyword=beef&category=A&price_min=10&price_max=100")
        assert resp.status_code == 200

    def test_get_distinct_all(self, client):
        c, svc = client
        svc.get_distinct_options.return_value = {"success": True, "data": {"source": ["s1"]}}
        resp = c.get("/api/v1/market-data/distinct-all")
        assert resp.status_code == 200

    def test_get_distinct_all_error(self, client):
        c, svc = client
        svc.get_distinct_options.return_value = {"success": False, "error": "err"}
        resp = c.get("/api/v1/market-data/distinct-all")
        assert resp.status_code == 500

    def test_get_distinct_field(self, client):
        c, svc = client
        svc.get_distinct_field.return_value = {"success": True, "data": ["A", "B"]}
        resp = c.get("/api/v1/market-data/distinct/产品分类")
        assert resp.status_code == 200

    def test_get_statistics(self, client):
        c, svc = client
        svc.get_statistics.return_value = {"success": True, "data": {"total": 42}}
        resp = c.get("/api/v1/market-data/statistics")
        assert resp.status_code == 200

    def test_get_aggregated_data(self, client):
        c, svc = client
        svc.get_aggregated_data.return_value = {
            "success": True,
            "data": [],
            "total_series": 1,
            "total_points": 30,
            "filters_applied": {},
        }
        resp = c.get("/api/v1/market-data/aggregated?group_by=date")
        assert resp.status_code == 200

    def test_get_aggregated_data_error(self, client):
        c, svc = client
        svc.get_aggregated_data.return_value = {"success": False, "error": "fail"}
        resp = c.get("/api/v1/market-data/aggregated")
        assert resp.status_code == 500

    def test_export_products_success(self, client):
        c, svc = client
        svc.export_products.return_value = (
            iter([b"id,name\n1,test"]),
            "products.csv",
            1,
        )
        resp = c.get("/api/v1/market-data/export")
        assert resp.status_code == 200

    def test_export_products_exception(self, client):
        c, svc = client
        svc.export_products.side_effect = Exception("Export failed")
        resp = c.get("/api/v1/market-data/export")
        assert resp.status_code == 500

    def test_create_product_success(self, client):
        c, svc = client
        result = MagicMock()
        result.success = True
        result.product_id = 1
        result.data = {"name": "Test"}
        svc.create_product.return_value = result
        resp = c.post("/api/v1/market-data/products", json={"name": "Test", "category": "A"})
        assert resp.status_code == 200

    def test_create_product_failure(self, client):
        c, svc = client
        result = MagicMock()
        result.success = False
        result.error = "Validation failed"
        svc.create_product.return_value = result
        resp = c.post("/api/v1/market-data/products", json={"name": "Bad"})
        assert resp.status_code == 400

    def test_batch_delete_success(self, client):
        c, svc = client
        svc.batch_delete_products.return_value = {"success": True, "message": "Deleted 3"}
        resp = c.post("/api/v1/market-data/products/batch-delete", json={"ids": [1, 2, 3]})
        assert resp.status_code == 200

    def test_batch_delete_failure(self, client):
        c, svc = client
        svc.batch_delete_products.return_value = {"success": False, "error": "err"}
        resp = c.post("/api/v1/market-data/products/batch-delete", json={"ids": [1]})
        assert resp.status_code == 400

    def test_get_product_found(self, client):
        c, svc = client
        svc.get_product.return_value = {"id": 1, "name": "Product"}
        resp = c.get("/api/v1/market-data/products/1")
        assert resp.status_code == 200

    def test_get_product_not_found(self, client):
        c, svc = client
        svc.get_product.return_value = None
        resp = c.get("/api/v1/market-data/products/999")
        assert resp.status_code == 404

    def test_update_product_success(self, client):
        c, svc = client
        result = MagicMock()
        result.not_found = False
        result.success = True
        result.product_id = 1
        result.data = {"name": "Updated"}
        svc.update_product.return_value = result
        resp = c.put("/api/v1/market-data/products/1", json={"name": "Updated"})
        assert resp.status_code == 200

    def test_update_product_not_found(self, client):
        c, svc = client
        result = MagicMock()
        result.not_found = True
        result.success = False
        svc.update_product.return_value = result
        resp = c.put("/api/v1/market-data/products/999", json={"name": "X"})
        assert resp.status_code == 404

    def test_update_product_validation_error(self, client):
        c, svc = client
        result = MagicMock()
        result.not_found = False
        result.success = False
        result.error = "bad data"
        svc.update_product.return_value = result
        resp = c.put("/api/v1/market-data/products/1", json={"name": "X"})
        assert resp.status_code == 400

    def test_delete_product_success(self, client):
        c, svc = client
        result = MagicMock()
        result.success = True
        result.error = None
        svc.delete_product.return_value = result
        resp = c.delete("/api/v1/market-data/products/1")
        assert resp.status_code == 200

    def test_delete_product_not_found(self, client):
        c, svc = client
        result = MagicMock()
        result.success = False
        result.error = "产品不存在"
        svc.delete_product.return_value = result
        resp = c.delete("/api/v1/market-data/products/999")
        assert resp.status_code == 404

    def test_delete_product_other_error(self, client):
        c, svc = client
        result = MagicMock()
        result.success = False
        result.error = "删除失败"
        svc.delete_product.return_value = result
        resp = c.delete("/api/v1/market-data/products/1")
        assert resp.status_code == 400


# ═══════════════════════════════════════════════════════════════════════════════
# market_insight_router 测试 (mock MarketInsightService via dependency_overrides)
# ═══════════════════════════════════════════════════════════════════════════════


class TestMarketInsightRouter:
    """行情洞察 API — mock MarketInsightService"""

    @pytest.fixture
    def client(self, mock_user):
        from backend.src.apps.market_data.infrastructure.market_insight_service import get_market_insight_service
        from backend.src.apps.market_insight.api.routers.market_insight_router import router

        mock_instance = MagicMock()
        app, c = _make_app(router, mock_user)
        app.dependency_overrides[get_market_insight_service] = lambda: mock_instance
        return c, mock_instance

    def test_get_models(self, client):
        c, svc = client
        with patch("backend.src.apps.market_insight.domain.registry.insight_registry") as reg:
            reg.autodiscover = MagicMock()
            reg.list_models.return_value = []
            resp = c.get("/api/v1/market-insight/models")
            assert resp.status_code == 200
            assert resp.json()["error"] is None

    def test_get_model_schema(self, client):
        c, svc = client
        with patch("backend.src.apps.market_insight.domain.registry.insight_registry") as reg:
            reg.autodiscover = MagicMock()
            reg.get_schema.return_value = {"params": []}
            resp = c.get("/api/v1/market-insight/models/prophet/schema")
            assert resp.status_code == 200

    def test_get_model_schema_not_found(self, client):
        c, svc = client
        with patch("backend.src.apps.market_insight.domain.registry.insight_registry") as reg:
            reg.autodiscover = MagicMock()
            reg.get_schema.side_effect = KeyError("not found")
            resp = c.get("/api/v1/market-insight/models/nonexistent/schema")
            assert resp.status_code == 404

    def test_upload_source_bad_suffix(self, client):
        c, _ = client
        resp = c.post(
            "/api/v1/market-insight/upload-source",
            files={"file": ("test.txt", b"hello", "text/plain")},
        )
        assert resp.status_code == 400

    def test_upload_source_too_large(self, client):
        c, _ = client
        big = b"x" * (10 * 1024 * 1024 + 1)
        resp = c.post(
            "/api/v1/market-insight/upload-source",
            files={"file": ("big.xlsx", big, "application/octet-stream")},
        )
        assert resp.status_code == 400

    def test_upload_source_success(self, client):
        c, svc = client
        svc.sync_excel_to_sqlite.return_value = {"tables": ["sheet1"]}
        resp = c.post(
            "/api/v1/market-insight/upload-source",
            files={"file": ("data.xlsx", b"fake xlsx", "application/octet-stream")},
        )
        assert resp.status_code == 200

    def test_upload_source_value_error(self, client):
        c, svc = client
        svc.sync_excel_to_sqlite.side_effect = ValueError("bad format")
        resp = c.post(
            "/api/v1/market-insight/upload-source",
            files={"file": ("data.xlsx", b"fake", "application/octet-stream")},
        )
        assert resp.status_code == 400

    def test_analyze_configured_not_configured(self, client):
        c, svc = client
        svc.get_source_config.return_value = {"excel_path": ""}
        resp = c.get("/api/v1/market-insight/analyze")
        assert resp.status_code == 404

    def test_analyze_configured_exception(self, client):
        c, svc = client
        svc.get_source_config.side_effect = Exception("db error")
        resp = c.get("/api/v1/market-insight/analyze")
        assert resp.status_code == 500

    def test_get_source_config(self, client):
        c, svc = client
        svc.get_source_config.return_value = {"excel_path": "/path/to/file.xlsx", "target_col": "total"}
        svc.get_source_config_public.return_value = {"last_synced_at": "2025-01-01"}
        resp = c.get("/api/v1/market-insight/source-config")
        assert resp.status_code == 200
        body = resp.json()
        assert body["data"]["last_synced_at"] == "2025-01-01"

    def test_get_source_config_exception(self, client):
        c, svc = client
        svc.get_source_config.side_effect = Exception("fail")
        resp = c.get("/api/v1/market-insight/source-config")
        assert resp.status_code == 500

    def test_update_target_config(self, client):
        c, svc = client
        svc.update_target_config.return_value = {"saved": True}
        resp = c.post("/api/v1/market-insight/source-config", json={"target_col": "value", "target_label": "值"})
        assert resp.status_code == 200

    def test_update_target_config_value_error(self, client):
        c, svc = client
        svc.update_target_config.side_effect = ValueError("col not found")
        resp = c.post("/api/v1/market-insight/source-config", json={"target_col": "bad", "target_label": "X"})
        assert resp.status_code == 400

    def test_get_available_columns(self, client):
        c, svc = client
        svc.get_available_columns.return_value = ["col1", "col2"]
        resp = c.get("/api/v1/market-insight/available-columns")
        assert resp.status_code == 200
        assert resp.json()["data"] == ["col1", "col2"]

    def test_get_available_columns_exception(self, client):
        c, svc = client
        svc.get_available_columns.side_effect = Exception("fail")
        resp = c.get("/api/v1/market-insight/available-columns")
        assert resp.status_code == 500

    def test_get_history_table(self, client):
        c, svc = client
        svc.get_history_table.return_value = {"rows": [], "total": 0}
        resp = c.get("/api/v1/market-insight/history-table?page=1&page_size=10")
        assert resp.status_code == 200

    def test_get_history_table_with_filters(self, client):
        c, svc = client
        svc.get_history_table.return_value = {"rows": [], "total": 0}
        import json

        resp = c.get(
            "/api/v1/market-insight/history-table?filters=" + json.dumps({"source": ["A"]}),
        )
        assert resp.status_code == 200

    def test_get_runtime_config(self, client):
        c, svc = client
        svc.get_runtime_config.return_value = {"model_mode": "auto"}
        resp = c.get("/api/v1/market-insight/runtime-config")
        assert resp.status_code == 200

    def test_save_runtime_config(self, client):
        c, svc = client
        svc.set_runtime_config.return_value = {"saved": True}
        resp = c.post("/api/v1/market-insight/runtime-config", json={"runtime_config": {"model_mode": "prophet"}})
        assert resp.status_code == 200

    def test_save_runtime_config_value_error(self, client):
        c, svc = client
        svc.set_runtime_config.side_effect = ValueError("bad config")
        resp = c.post("/api/v1/market-insight/runtime-config", json={"runtime_config": {}})
        assert resp.status_code == 400

    def test_save_forecast_version(self, client):
        c, svc = client
        svc.save_forecast_version.return_value = {"id": "v1"}
        resp = c.post("/api/v1/market-insight/forecast-versions", json={"version": {"model": "prophet"}})
        assert resp.status_code == 200

    def test_delete_forecast_version(self, client):
        c, svc = client
        svc.delete_forecast_version.return_value = {"deleted": True}
        resp = c.delete("/api/v1/market-insight/forecast-versions/v1")
        assert resp.status_code == 200

    def test_get_report_success(self, client):
        c, svc = client
        svc.calculate.return_value = {"forecast": [1.5, 2.0]}
        resp = c.get("/api/v1/market-insight/report?horizon=3&model_mode=auto")
        assert resp.status_code == 200

    def test_get_report_file_not_found(self, client):
        c, svc = client
        svc.calculate.side_effect = FileNotFoundError("data file missing")
        resp = c.get("/api/v1/market-insight/report")
        assert resp.status_code == 404

    def test_get_report_value_error(self, client):
        c, svc = client
        svc.calculate.side_effect = ValueError("bad params")
        resp = c.get("/api/v1/market-insight/report")
        assert resp.status_code == 400

    def test_get_factor_indicators(self, client):
        c, svc = client
        svc.get_available_indicators.return_value = [{"name": "total_import"}]
        resp = c.get("/api/v1/market-insight/factor-indicators")
        assert resp.status_code == 200

    def test_get_factor_analysis(self, client):
        c, svc = client
        svc.calculate_factor_analysis.return_value = {"components": []}
        resp = c.get("/api/v1/market-insight/factor-analysis?method=pca&variables=col1,col2")
        assert resp.status_code == 200

    def test_get_factor_analysis_empty_variables(self, client):
        c, svc = client
        resp = c.get("/api/v1/market-insight/factor-analysis?method=pca&variables=")
        # HTTPException(400) 直接返回 400（不再被 broad except 吞掉）
        assert resp.status_code == 400

    def test_get_factor_analysis_value_error(self, client):
        c, svc = client
        svc.calculate_factor_analysis.side_effect = ValueError("bad method")
        resp = c.get("/api/v1/market-insight/factor-analysis?method=pca&variables=col1")
        assert resp.status_code == 400

    def test_get_factor_data_quality(self, client):
        c, svc = client
        svc.diagnose_factor.return_value = {"quality": "good"}
        resp = c.get("/api/v1/market-insight/factor-data-quality?variables=col1,col2")
        assert resp.status_code == 200

    def test_get_factor_data_quality_empty_variables(self, client):
        c, svc = client
        resp = c.get("/api/v1/market-insight/factor-data-quality?variables=")
        # HTTPException(400) 直接返回 400（不再被 broad except 吞掉）
        assert resp.status_code == 400


# ═══════════════════════════════════════════════════════════════════════════════
# article_crawler_router 测试 (mock DB)
# ═══════════════════════════════════════════════════════════════════════════════


@pytest.mark.skip(reason="beef 路由模块已重构，私有函数移至服务层")
class TestArticleCrawlerRouter:
    """文章爬虫控制 + 调度 API — mock backend.src.apps.beef_crawler.database"""

    @pytest.fixture
    def client(self):
        from backend.src.apps.market_data.api.beef.article_crawler import router

        app = FastAPI()
        app.include_router(router)
        return TestClient(app)

    def test_get_scheduler_config(self, client):
        with patch("backend.src.apps.beef_crawler.database.get_scheduler_config") as mock_cfg:
            mock_cfg.return_value = {"enabled": True, "interval_hours": 6}
            resp = client.get("/api/v1/article-crawler/schedule/config")
            assert resp.status_code == 200
            assert resp.json()["code"] == 0

    def test_get_spider_schedules(self, client):
        with patch("backend.src.apps.beef_crawler.database.get_spider_schedules") as mock_sched:
            mock_sched.return_value = [{"spider_name": "s1", "enabled": True}]
            resp = client.get("/api/v1/article-crawler/schedule/spiders")
            assert resp.status_code == 200
            assert resp.json()["code"] == 0


@pytest.mark.skip(reason="beef 路由模块已重构，私有函数移至服务层")
class TestBeefCrawlRouter:
    """爬虫控制 API"""

    @pytest.fixture
    def client(self, mock_beef_crawler_modules):
        from backend.src.apps.market_data.api.beef.article_crawler import router

        app = FastAPI()
        app.include_router(router)
        return TestClient(app)

    def test_manual_crawl(self, client):
        resp = client.post("/api/v1/article-crawler/ddd/manual")
        assert resp.status_code == 200
        assert resp.json()["code"] in (0, -1)

    def test_stop_crawl(self, client):
        resp = client.post("/api/v1/article-crawler/ddd/stop")
        assert resp.status_code == 200
        assert resp.json()["code"] in (0, -1)

    def test_crawl_status_no_progress(self, client, mock_beef_crawler_modules):
        mock_beef_crawler_modules[
            "backend.src.apps.beef_crawler.schedulers.article_scheduler"
        ].get_status.return_value = {"running": False}
        resp = client.get("/api/v1/article-crawler/status")
        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] == 0
        assert body["data"]["running"] is False

    def test_crawl_logs(self, client):
        with patch("backend.src.apps.market_data.api.beef.article_crawler._get_conn") as mock_get_conn:
            mock_conn_inst = MagicMock()
            mock_cursor = MagicMock()
            mock_cursor.execute.return_value.fetchall.return_value = []
            mock_conn_inst.cursor.return_value = mock_cursor
            mock_get_conn.return_value.__enter__ = MagicMock(return_value=mock_conn_inst)
            mock_get_conn.return_value.__exit__ = MagicMock(return_value=False)
            resp = client.get("/api/v1/article-crawler/logs?limit=5")
            assert resp.status_code == 200
            assert resp.json()["data"] == []

    def test_crawl_progress_no_data(self, client):
        with patch("backend.src.apps.market_data.api.beef.article_crawler._get_conn") as mock_get_conn:
            mock_conn_inst = MagicMock()
            mock_cursor = MagicMock()
            mock_cursor.execute.return_value.fetchone.return_value = None
            mock_conn_inst.cursor.return_value = mock_cursor
            mock_get_conn.return_value.__enter__ = MagicMock(return_value=mock_conn_inst)
            mock_get_conn.return_value.__exit__ = MagicMock(return_value=False)
            resp = client.get("/api/v1/article-crawler/progress")
            assert resp.status_code == 200
            assert resp.json()["data"]["running"] is False


# ═══════════════════════════════════════════════════════════════════════════════
# beef monitor_router 测试
# ═══════════════════════════════════════════════════════════════════════════════


@pytest.mark.skip(reason="beef 路由模块已重构，私有函数移至服务层")
class TestBeefCiferMonitorRouter:
    """海关总署 CIFER 监控 API — 独立路由 /api/v1/cifer-monitor"""

    @pytest.fixture
    def client(self):
        from backend.src.apps.market_data.api.beef.cifer_monitor import router

        app = FastAPI()
        app.include_router(router)
        return TestClient(app)

    def test_trigger_crawl(self, client):
        resp = client.post("/api/v1/cifer-monitor/crawl")
        assert resp.status_code == 200
        # 未运行 mock，真实 DB 路径可能报错或 code=0
        body = resp.json()
        assert body["code"] in (0, -1)

    def test_cancel_crawl(self, client):
        resp = client.post("/api/v1/cifer-monitor/cancel")
        assert resp.status_code == 200
        assert resp.json()["code"] == -1  # 未在运行

    def test_get_status(self, client):
        with patch("backend.src.apps.market_data.api.beef.cifer_monitor._db_get_monitor_progress") as mock_prog:
            mock_prog.return_value = {"running": False, "progress": 0, "current_page": 0, "total_pages": 0}
            resp = client.get("/api/v1/cifer-monitor/status")
            assert resp.status_code == 200
            assert resp.json()["code"] == 0

    def test_get_enterprises(self, client):
        with patch("backend.src.apps.market_data.api.beef.cifer_monitor._db_get_monitor_enterprises") as mock_ent:
            mock_ent.return_value = [
                {
                    "id": 1,
                    "source": "海关总署CIFER查询",
                    "enterprise_name": "Test Co",
                    "status": "Active",
                    "crawl_time": "2025-01-01",
                },
            ]
            resp = client.get("/api/v1/cifer-monitor/enterprises")
            assert resp.status_code == 200
            body = resp.json()
            assert body["data"]["stats"]["total_enterprises"] == 1

    def test_get_filter_options(self, client):
        with patch("backend.src.apps.market_data.api.beef.cifer_monitor._db_get_monitor_filter_options") as mock_opts:
            mock_opts.return_value = {"country": ["Brazil"], "product_category": [], "status": []}
            resp = client.get("/api/v1/cifer-monitor/filter-options")
            assert resp.status_code == 200

    def test_clear_change_records(self, client):
        with patch(
            "backend.src.apps.market_data.api.beef.cifer_monitor._db_clear_monitor_change_records"
        ) as mock_clear:
            mock_clear.return_value = 5
            resp = client.post("/api/v1/cifer-monitor/change-records/clear")
            assert resp.status_code == 200
            assert resp.json()["data"]["deleted"] == 5

    def test_get_schedule_config(self, client):
        with patch("backend.src.apps.market_data.api.beef.cifer_monitor._db_get_monitor_schedule_config") as mock_cfg:
            mock_cfg.return_value = {
                "enabled": True,
                "interval_hours": 24,
                "cifer_enabled": True,
                "cifer_interval_hours": 24,
            }
            resp = client.get("/api/v1/cifer-monitor/schedule/config")
            assert resp.status_code == 200

    def test_save_schedule_config_success(self, client):
        with patch("backend.src.apps.market_data.api.beef.cifer_monitor._db_save_monitor_schedule_config") as mock_save:
            mock_save.return_value = None
            resp = client.post(
                "/api/v1/cifer-monitor/schedule/config",
                json={
                    "enabled": True,
                    "interval_hours": 24,
                    "cifer_enabled": True,
                    "cifer_interval_hours": 24,
                },
            )
            assert resp.status_code == 200

    def test_save_schedule_config_invalid_interval(self, client):
        resp = client.post(
            "/api/v1/cifer-monitor/schedule/config",
            json={
                "enabled": True,
                "interval_hours": 99,
                "cifer_enabled": True,
                "cifer_interval_hours": 24,
            },
        )
        assert resp.status_code == 200
        assert resp.json()["code"] == -1

    def test_batch_delete_enterprises_success(self, client):
        with patch(
            "backend.src.apps.market_data.api.beef.cifer_monitor._db_batch_delete_monitor_enterprises"
        ) as mock_del:
            mock_del.return_value = 3
            resp = client.post("/api/v1/cifer-monitor/enterprises/batch-delete", json={"ids": [1, 2, 3]})
            assert resp.status_code == 200
            assert resp.json()["data"]["deleted"] == 3

    def test_batch_delete_enterprises_invalid_ids(self, client):
        resp = client.post("/api/v1/cifer-monitor/enterprises/batch-delete", json={"ids": "not-a-list"})
        assert resp.status_code == 200
        assert resp.json()["code"] == -1

    def test_batch_delete_enterprises_empty_ids(self, client):
        resp = client.post("/api/v1/cifer-monitor/enterprises/batch-delete", json={"ids": []})
        assert resp.status_code == 200
        assert resp.json()["code"] == -1


# ═══════════════════════════════════════════════════════════════════════════════
# articles_router 辅助函数测试
# ═══════════════════════════════════════════════════════════════════════════════


@pytest.mark.skip(reason="beef 路由模块已重构，私有函数移至服务层")
class TestArticlesHelpers:
    """articles.py 辅助函数单元测试"""

    def test_is_chinese_true(self):
        from backend.src.apps.market_data.api.beef.articles import _is_chinese

        assert _is_chinese("你好世界") is True

    def test_is_chinese_false(self):
        from backend.src.apps.market_data.api.beef.articles import _is_chinese

        assert _is_chinese("hello world") is False

    def test_is_chinese_empty(self):
        from backend.src.apps.market_data.api.beef.articles import _is_chinese

        assert _is_chinese("") is False

    def test_get_url_hash(self):
        from backend.src.apps.market_data.api.beef.articles import _get_url_hash

        h1 = _get_url_hash("https://example.com/article/1")
        h2 = _get_url_hash("https://example.com/article/1")
        h3 = _get_url_hash("https://example.com/article/2")
        assert len(h1) == 32
        assert h1 == h2
        assert h1 != h3

    def test_build_fts_query_non_chinese(self):
        from backend.src.apps.market_data.api.beef.articles import _build_fts_query

        result = _build_fts_query("beef cattle")
        assert result == "beef cattle*"

    def test_build_fts_query_empty(self):
        from backend.src.apps.market_data.api.beef.articles import _build_fts_query

        assert _build_fts_query("") == ""


# ═══════════════════════════════════════════════════════════════════════════════
# backtrader_execution 辅助函数测试
# ═══════════════════════════════════════════════════════════════════════════════


@pytest.mark.skip(
    reason="_normalize_strategy_id/_resolve_strategy_data_contract/_collect_strategy_params 已从 backtrader_execution 中移除"
)
class TestBacktraderExecutionHelpers:
    """backtrader_execution.py 辅助函数单元测试"""

    def test_normalize_strategy_id_default(self):
        from backend.src.apps.backtest.api.backtrader_execution import _normalize_strategy_id

        mock_req = MagicMock()
        mock_req.strategy = "SMA_Cross"
        mock_req.strategy_type = None
        assert _normalize_strategy_id(mock_req) == "SMA_Cross"

    def test_normalize_strategy_id_grid_trading_strategy(self):
        from backend.src.apps.backtest.api.backtrader_execution import _normalize_strategy_id

        mock_req = MagicMock()
        mock_req.strategy = "GridTradingStrategy"
        mock_req.strategy_type = None
        assert _normalize_strategy_id(mock_req) == "Grid"

    def test_normalize_strategy_id_grid_type(self):
        from backend.src.apps.backtest.api.backtrader_execution import _normalize_strategy_id

        mock_req = MagicMock()
        mock_req.strategy = "custom_grid"
        mock_req.strategy_type = "grid"
        assert _normalize_strategy_id(mock_req) == "Grid"

    def test_build_engine_result_payload_dict(self):
        from backend.src.apps.backtest.api.backtrader_execution import build_engine_result_payload

        result = {
            "symbol": "600519.SH",
            "summary": {"sharpe_ratio": 1.5},
            "equity_curve": [],
            "trades": [],
            "kline": [],
            "indicators": {},
            "meta": {},
        }
        payload = build_engine_result_payload(result)
        assert payload["symbol"] == "600519.SH"
        assert payload["summary"]["sharpe_ratio"] == 1.5

    def test_build_engine_result_payload_empty_dict(self):
        from backend.src.apps.backtest.api.backtrader_execution import build_engine_result_payload

        payload = build_engine_result_payload({})
        assert payload["symbol"] is None
        assert payload["summary"] is None
        # dict branch uses result.get() which returns None for missing keys
        assert payload["equity_curve"] is None

    def test_resolve_strategy_data_contract_default(self):
        from backend.src.apps.backtest.api.backtrader_execution import _resolve_strategy_data_contract

        mock_req = MagicMock()
        mock_req.strategy = "SMA_Cross"
        mock_req.data_profile = None
        mock_req.required_columns = None
        contract = _resolve_strategy_data_contract(mock_req)
        assert "profile_id" in contract
        assert "required_columns" in contract

    def test_collect_strategy_params_empty(self):
        from backend.src.apps.backtest.api.backtrader_execution import _collect_strategy_params

        mock_req = MagicMock()
        mock_req.params = None
        for attr in [
            "fast_period",
            "slow_period",
            "maperiod",
            "exitbars",
            "fast_window",
            "slow_window",
            "atr_window",
            "risk_appetite",
            "contract_size",
            "max_holding_window",
            "sma1",
            "sma2",
            "period_atr",
            "printlog",
            "open_twice",
            "obs_window",
            "noon_obs_window",
            "morning_begin",
            "morning_end",
            "afternoon_begin",
            "afternoon_end",
            "period_value",
            "devfactor",
            "oversold",
            "overbought",
            "threshold",
            "hold_bars",
            "entry_period",
            "exit_period",
            "atr_period",
            "risk_pct",
            "max_pyramids",
            "atr_mult",
            "trailing_percent",
            "rumi_window",
            "capital",
            "rev",
            "use_stop",
            "atr_mult_stoploss",
            "atr_mult_takeprofit",
            "trade_start_time",
            "force_close_time",
            "grid_size",
            "grid_count",
            "upper_price",
            "lower_price",
            "base_price",
            "base_volume",
            "max_position",
        ]:
            setattr(mock_req, attr, None)
        mock_req.strategy = "UnknownStrategy"
        mock_req.strategy_type = None
        params = _collect_strategy_params(mock_req)
        assert isinstance(params, dict)

    def test_collect_strategy_params_with_flat_params(self):
        from backend.src.apps.backtest.api.backtrader_execution import _collect_strategy_params

        mock_req = MagicMock()
        mock_req.params = None
        mock_req.fast_period = 10
        mock_req.slow_period = 20
        mock_req.maperiod = 30
        mock_req.strategy = "NonExistent"
        mock_req.strategy_type = None
        for attr in [
            "exitbars",
            "fast_window",
            "slow_window",
            "atr_window",
            "risk_appetite",
            "contract_size",
            "max_holding_window",
            "sma1",
            "sma2",
            "period_atr",
            "printlog",
            "open_twice",
            "obs_window",
            "noon_obs_window",
            "morning_begin",
            "morning_end",
            "afternoon_begin",
            "afternoon_end",
            "period_value",
            "devfactor",
            "oversold",
            "overbought",
            "threshold",
            "hold_bars",
            "entry_period",
            "exit_period",
            "atr_period",
            "risk_pct",
            "max_pyramids",
            "atr_mult",
            "trailing_percent",
            "rumi_window",
            "capital",
            "rev",
            "use_stop",
            "atr_mult_stoploss",
            "atr_mult_takeprofit",
            "trade_start_time",
            "force_close_time",
            "grid_size",
            "grid_count",
            "upper_price",
            "lower_price",
            "base_price",
            "base_volume",
            "max_position",
        ]:
            setattr(mock_req, attr, None)
        params = _collect_strategy_params(mock_req)
        assert params["fast_period"] == 10
        assert params["slow_period"] == 20
        assert params["maperiod"] == 30


# ═══════════════════════════════════════════════════════════════════════════════
# monitor helper function tests
# ═══════════════════════════════════════════════════════════════════════════════


@pytest.mark.skip(reason="beef 路由模块已重构，私有函数移至服务层")
class TestMonitorHelpers:
    """monitor.py 辅助函数测试"""

    def test_normalize_monitor_value_none(self):
        from backend.src.apps.market_data.api.beef.cifer_monitor import _normalize_monitor_value

        assert _normalize_monitor_value(None) == ""

    def test_normalize_monitor_value_string(self):
        from backend.src.apps.market_data.api.beef.cifer_monitor import _normalize_monitor_value

        assert _normalize_monitor_value("  hello  ") == "hello"

    def test_parse_product_types_none(self):
        from backend.src.apps.market_data.api.beef.cifer_monitor import _parse_product_types

        assert _parse_product_types(None) == {}

    def test_parse_product_types_empty(self):
        from backend.src.apps.market_data.api.beef.cifer_monitor import _parse_product_types

        assert _parse_product_types("") == {}

    def test_parse_product_types_valid_json(self):
        from backend.src.apps.market_data.api.beef.cifer_monitor import _parse_product_types

        result = _parse_product_types('{"china_reg_no": "CN123"}')
        assert result["china_reg_no"] == "CN123"

    def test_parse_product_types_invalid_json(self):
        from backend.src.apps.market_data.api.beef.cifer_monitor import _parse_product_types

        assert _parse_product_types("not json") == {}

    def test_parse_product_types_non_dict(self):
        from backend.src.apps.market_data.api.beef.cifer_monitor import _parse_product_types

        assert _parse_product_types("[1,2,3]") == {}

    def test_db_get_monitor_progress(self):
        from backend.src.apps.market_data.api.beef.cifer_monitor import _db_get_monitor_progress

        result = _db_get_monitor_progress()
        assert "running" in result
        assert isinstance(result["running"], bool)


# ═══════════════════════════════════════════════════════════════════════════════
# comparison_router _next_id 辅助函数测试
# ═══════════════════════════════════════════════════════════════════════════════


class TestComparisonHelpers:
    """comparison_router 辅助函数"""

    def test_next_id_increments(self):
        import backend.src.apps.backtest.api.comparison_router as mod

        original = mod._cmp_id_seq
        mod._cmp_id_seq = 0
        id1 = mod._next_id()
        id2 = mod._next_id()
        assert id1 == "cmp-000001"
        assert id2 == "cmp-000002"
        mod._cmp_id_seq = original


# ═══════════════════════════════════════════════════════════════════════════════
# safe_api 辅助函数测试
# ═══════════════════════════════════════════════════════════════════════════════


class TestSafeApiHelper:
    """safe_api_call 辅助函数测试"""

    def test_safe_api_call_success(self):
        from backend.src.shared.core.safe_api import safe_api_call

        result = safe_api_call(lambda: {"key": "value"})
        assert result == {"key": "value"}

    def test_safe_api_call_exception(self):
        from fastapi import HTTPException

        from backend.src.shared.core.safe_api import safe_api_call

        with pytest.raises(HTTPException) as exc_info:
            safe_api_call(lambda: 1 / 0, error_msg="计算失败")
        assert exc_info.value.status_code == 500

    def test_safe_api_call_reraise_http_exception(self):
        from fastapi import HTTPException

        from backend.src.shared.core.safe_api import safe_api_call

        def raise_http():
            raise HTTPException(status_code=404, detail="not found")

        with pytest.raises(HTTPException) as exc_info:
            safe_api_call(raise_http, reraise=(HTTPException,))
        assert exc_info.value.status_code == 404

    def test_safe_api_call_reraise_custom(self):
        from backend.src.shared.core.safe_api import safe_api_call

        class CustomError(Exception):
            pass

        def raise_custom():
            raise CustomError("custom")

        with pytest.raises(CustomError):
            safe_api_call(raise_custom, reraise=(CustomError,))
