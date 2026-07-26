"""
Comprehensive router coverage boost tests.

Covers 11 low-coverage router modules:
  1. market_sktime_router.py (sktime)
  2. gateway_router.py (gateway)
  3. backtrader_router.py (backtrader)
  4. market_data_v2_router.py (market-data)
  5. performance_router.py (performance)
  6. realtime_router.py (realtime)
  7. drill_down.py (drill-down)
  8. health.py (health)
  9. cache.py (cache)
 10. metrics_router.py (metrics)
 11. factor_router.py (factors)

Self-contained: does not depend on conftest.py fixtures.
"""

from __future__ import annotations

import json as _json
from unittest.mock import MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

# ── Constants ──────────────────────────────────────────────────────────────────

FAKE_USER = {
    "sub": "test-user",
    "email": "test@example.com",
    "role": "admin",
    "app_metadata": {"role": "admin"},
}

SKTIME_IDENTITY = {
    "user_id": "test-user",
    "tenant_id": None,
    "roles": ["admin"],
}


def _safe_call_passthrough(fn, **_kw):
    """Mock safe_api_call: call fn() directly, ignoring error_msg / reraise."""
    return fn()


# shared equity curve payload for performance router tests
_EQUITY_CURVE = [
    {"date": "2024-01-01", "value": 100000.0},
    {"date": "2024-01-02", "value": 101000.0},
    {"date": "2024-01-03", "value": 99000.0},
]

# shared base backtest request (matches BacktestRequest schema)
_BASE_BT = {
    "symbol": "AAPL",
    "strategy": "MACross",
    "start_date": "2024-01-01",
    "end_date": "2024-12-31",
    "initial_capital": 100000,
    "commission": 0.001,
}


# ═══════════════════════════════════════════════════════════════════════════════
# 1. TestMarketSktimeRouter
# ═══════════════════════════════════════════════════════════════════════════════


class TestMarketSktimeRouter:
    """Tests for backend/routers/sktime/market_sktime_router.py (27 endpoints)."""

    @pytest.fixture
    def client_and_mock(self):
        import importlib

        mock_service = MagicMock()
        with (
            patch(
                "backend.core.dependencies.check_sktime_permission",
                return_value=lambda: SKTIME_IDENTITY,
            ),
            patch(
                "backend.core.safe_api.safe_api_call",
                side_effect=_safe_call_passthrough,
            ),
        ):
            # 先 import 子模块再 reload，让 patch 后的 check_sktime_permission 生效
            from backend.routers.sktime import market_sktime_router as router_mod

            importlib.reload(router_mod)
            from backend.routers.sktime.market_sktime_router import router as reloaded_router

            original = router_mod.market_sktime_service
            router_mod.market_sktime_service = mock_service

            from backend.core.auth import get_current_user

            app = FastAPI()
            app.include_router(reloaded_router)
            app.dependency_overrides[get_current_user] = lambda: FAKE_USER
            yield TestClient(app), mock_service

            router_mod.market_sktime_service = original

    # ── GET endpoints ──────────────────────────────────────────────────────

    def test_get_overview(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_overview.return_value = {}
        r = client.get("/api/v1/market-sktime/overview")
        assert r.status_code == 200

    def test_get_health(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_health_status.return_value = {"status": "ok"}
        r = client.get("/api/v1/market-sktime/health")
        assert r.status_code == 200

    def test_get_models(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_model_list.return_value = []
        r = client.get("/api/v1/market-sktime/models")
        assert r.status_code == 200

    def test_get_models_catalog(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_model_catalog.return_value = []
        r = client.get("/api/v1/market-sktime/models/catalog")
        assert r.status_code == 200

    def test_get_model_schema(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_model_schema.return_value = {"params": {}}
        r = client.get("/api/v1/market-sktime/models/test_model/schema")
        assert r.status_code == 200

    def test_get_model_schema_not_found(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_model_schema.side_effect = KeyError("bad")
        r = client.get("/api/v1/market-sktime/models/bad_model/schema")
        assert r.status_code == 404

    def test_get_impulse_scenarios(self, client_and_mock):
        client, svc = client_and_mock
        svc.list_impulse_scenarios.return_value = []
        r = client.get("/api/v1/market-sktime/impulse-scenarios")
        assert r.status_code == 200

    def test_get_templates(self, client_and_mock):
        client, svc = client_and_mock
        svc.list_templates.return_value = []
        r = client.get("/api/v1/market-sktime/templates")
        assert r.status_code == 200

    def test_get_task(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_task.return_value = {
            "task_id": "test-task",
            "status": "done",
            "user_id": None,
            "tenant_id": None,
        }
        r = client.get("/api/v1/market-sktime/tasks/test-task")
        assert r.status_code == 200

    def test_get_task_forbidden(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_task.return_value = {
            "task_id": "t1",
            "status": "done",
            "user_id": "other-user",
            "tenant_id": None,
        }
        r = client.get("/api/v1/market-sktime/tasks/t1")
        assert r.status_code == 403

    def test_get_task_not_found(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_task.side_effect = ValueError("gone")
        r = client.get("/api/v1/market-sktime/tasks/gone")
        assert r.status_code == 404

    def test_get_result(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_result.return_value = {"result_id": "test-result", "task_id": None}
        r = client.get("/api/v1/market-sktime/results/test-result")
        assert r.status_code == 200

    def test_get_result_not_found(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_result.side_effect = ValueError("gone")
        r = client.get("/api/v1/market-sktime/results/gone")
        assert r.status_code == 404

    def test_get_result_versions(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_result.return_value = {"result_id": "r1", "task_id": None}
        svc.list_versions.return_value = []
        r = client.get("/api/v1/market-sktime/results/r1/versions")
        assert r.status_code == 200

    def test_get_result_bias_reviews(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_result.return_value = {"result_id": "r1", "task_id": None}
        svc.list_bias_reviews.return_value = []
        r = client.get("/api/v1/market-sktime/results/r1/bias-reviews")
        assert r.status_code == 200

    def test_get_result_export_chart(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_result.return_value = {"result_id": "r1", "task_id": None}
        svc.export_result_artifact.return_value = {
            "filename": "chart.png",
            "content": b"fake",
            "content_type": "image/png",
        }
        r = client.get("/api/v1/market-sktime/results/r1/export/chart")
        assert r.status_code == 200

    # ── POST endpoints ─────────────────────────────────────────────────────

    def test_post_project_series_preview(self, client_and_mock):
        client, svc = client_and_mock
        svc.preview_project_series.return_value = {"preview": True}
        r = client.post(
            "/api/v1/market-sktime/project-series/preview",
            json={"source_key": "test", "field": "price"},
        )
        assert r.status_code == 200

    def test_post_test_source(self, client_and_mock):
        client, svc = client_and_mock
        svc.test_project_source.return_value = {"valid": True}
        r = client.post(
            "/api/v1/market-sktime/project-series/test-source",
            json={"source_key": "test"},
        )
        assert r.status_code == 200

    def test_post_project_series(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_project_series.return_value = {"series": []}
        r = client.post(
            "/api/v1/market-sktime/project-series",
            json={"source_key": "test", "field": "price"},
        )
        assert r.status_code == 200

    def test_post_project_series_file_not_found(self, client_and_mock):
        """Covers FileNotFoundError → returns error + data_not_ready flag."""
        client, svc = client_and_mock
        svc.preview_project_series.side_effect = FileNotFoundError("data not ready")
        r = client.post(
            "/api/v1/market-sktime/project-series/preview",
            json={"source_key": "test", "field": "price"},
        )
        assert r.status_code == 200
        js = r.json()
        assert js["data"] is None
        assert js.get("data_not_ready") is True

    def test_post_market_data(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_market_data.return_value = {"dates": [], "values": []}
        r = client.post(
            "/api/v1/market-sktime/market-data",
            json={
                "source": "test",
                "symbol": "AAPL",
                "start_date": "2024-01-01",
                "end_date": "2024-12-31",
                "frequency": "D",
            },
        )
        assert r.status_code == 200

    def test_post_preprocess(self, client_and_mock):
        client, svc = client_and_mock
        svc.preprocess_series.return_value = {"ok": True}
        r = client.post(
            "/api/v1/market-sktime/preprocess",
            json={
                "dataset_name": "ds1",
                "series_name": "s1",
                "timestamps": ["2024-01-01", "2024-02-01", "2024-03-01"],
                "values": [1.0, 2.0, 3.0],
            },
        )
        assert r.status_code == 200

    def test_post_train(self, client_and_mock):
        client, svc = client_and_mock
        svc.train_model.return_value = {"task_id": "t1"}
        r = client.post(
            "/api/v1/market-sktime/train",
            json={
                "dataset_name": "ds1",
                "series_name": "s1",
                "timestamps": [
                    "2024-01-01",
                    "2024-02-01",
                    "2024-03-01",
                    "2024-04-01",
                    "2024-05-01",
                    "2024-06-01",
                ],
                "values": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0],
                "model_name": "arima",
            },
        )
        assert r.status_code == 200

    def test_post_predict(self, client_and_mock):
        client, svc = client_and_mock
        svc.predict.return_value = {"prediction": []}
        r = client.post(
            "/api/v1/market-sktime/predict",
            json={"model_id": "m1", "horizon": 6},
        )
        assert r.status_code == 200

    def test_post_impulse(self, client_and_mock):
        client, svc = client_and_mock
        svc.impulse_analysis.return_value = {"results": []}
        r = client.post(
            "/api/v1/market-sktime/impulse",
            json={"model_id": "m1", "horizon": 6},
        )
        assert r.status_code == 200

    def test_post_visualize(self, client_and_mock):
        client, svc = client_and_mock
        svc.build_chart_payload.return_value = {"chart": "data"}
        r = client.post(
            "/api/v1/market-sktime/visualize",
            json={"prediction_id": "p1"},
        )
        assert r.status_code == 200

    def test_post_analyze(self, client_and_mock):
        client, svc = client_and_mock
        svc.submit_analyze_task.return_value = {"task_id": "t2"}
        r = client.post(
            "/api/v1/market-sktime/analyze",
            json={
                "dataset_name": "ds1",
                "series_name": "s1",
                "timestamps": [
                    "2024-01-01",
                    "2024-02-01",
                    "2024-03-01",
                    "2024-04-01",
                    "2024-05-01",
                    "2024-06-01",
                ],
                "values": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0],
                "model_key": "arima",
            },
        )
        assert r.status_code == 200

    def test_post_impulse_scenarios(self, client_and_mock):
        client, svc = client_and_mock
        svc.save_impulse_scenario.return_value = {"id": "s1"}
        r = client.post(
            "/api/v1/market-sktime/impulse-scenarios",
            json={"name": "scenario1", "model_key": "arima"},
        )
        assert r.status_code == 200

    def test_post_templates(self, client_and_mock):
        client, svc = client_and_mock
        svc.save_template.return_value = {"id": "tpl1"}
        r = client.post(
            "/api/v1/market-sktime/templates",
            json={"name": "tpl1", "model_key": "arima"},
        )
        assert r.status_code == 200

    # ── PATCH endpoints ────────────────────────────────────────────────────

    def test_patch_result_version(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_result.return_value = {"result_id": "r1", "task_id": None}
        svc.update_version.return_value = {"version_id": "v1", "adopted": True}
        r = client.patch(
            "/api/v1/market-sktime/results/r1/versions/v1",
            json={"adopted": True},
        )
        assert r.status_code == 200

    def test_patch_bias_review(self, client_and_mock):
        client, svc = client_and_mock
        svc.update_bias_review.return_value = {"review_id": "rev1", "notes": "ok"}
        r = client.patch(
            "/api/v1/market-sktime/bias-reviews/rev1",
            json={"notes": "updated"},
        )
        assert r.status_code == 200


# ═══════════════════════════════════════════════════════════════════════════════
# 2. TestGatewayRouter
# ═══════════════════════════════════════════════════════════════════════════════


class TestGatewayRouter:
    """Tests for backend/routers/gateway/gateway_router.py (13 endpoints)."""

    @pytest.fixture
    def client_and_mock(self):
        from backend.core.auth import get_current_user
        from backend.routers.gateway.gateway_router import (
            gateway_protected_router,
            get_gateway_service,
            router,
        )

        mock_service = MagicMock()
        app = FastAPI()
        app.include_router(router)
        app.include_router(gateway_protected_router)
        app.dependency_overrides[get_current_user] = lambda: FAKE_USER
        app.dependency_overrides[get_gateway_service] = lambda: mock_service
        return TestClient(app), mock_service

    def test_get_health_public(self, client_and_mock):
        client, svc = client_and_mock
        svc.list_health.return_value = []
        r = client.get("/api/v1/gateway/health")
        assert r.status_code == 200

    def test_post_connect(self, client_and_mock):
        client, svc = client_and_mock
        svc.connect.return_value = {
            "gateway_key": "test_key",
            "message": "ok",
            "state": "connected",
        }
        r = client.post("/api/v1/gateway/connect", json={"exchange_type": "QMT"})
        assert r.status_code == 200

    def test_post_disconnect(self, client_and_mock):
        client, svc = client_and_mock
        svc.disconnect.return_value = {"gateway_key": "test_key", "message": "ok"}
        r = client.post("/api/v1/gateway/test_key/disconnect")
        assert r.status_code == 200

    def test_post_heartbeat(self, client_and_mock):
        client, svc = client_and_mock
        svc.heartbeat.return_value = {"status": "ok", "timestamp": 1234567890.0}
        r = client.post("/api/v1/gateway/test_key/heartbeat")
        assert r.status_code == 200

    def test_get_account(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_account.return_value = {"balance": 100000}
        r = client.get("/api/v1/gateway/test_key/account")
        assert r.status_code == 200

    def test_get_positions(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_positions.return_value = []
        r = client.get("/api/v1/gateway/test_key/positions")
        assert r.status_code == 200

    def test_get_orders(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_orders.return_value = []
        r = client.get("/api/v1/gateway/test_key/orders")
        assert r.status_code == 200

    def test_post_order(self, client_and_mock):
        client, svc = client_and_mock
        svc.submit_order.return_value = {"order_id": "o1"}
        r = client.post(
            "/api/v1/gateway/test_key/orders",
            json={
                "symbol": "AAPL",
                "volume": 100,
                "side": "buy",
                "order_type": "LIMIT",
                "price": 150.0,
            },
        )
        assert r.status_code == 200

    def test_delete_order(self, client_and_mock):
        client, svc = client_and_mock
        svc.cancel_order.return_value = True
        r = client.delete("/api/v1/gateway/test_key/orders/o1")
        assert r.status_code == 200

    def test_post_stop_loss(self, client_and_mock):
        client, svc = client_and_mock
        svc.set_stop_loss.return_value = "c1"
        r = client.post(
            "/api/v1/gateway/test_key/stop-loss",
            json={"symbol": "AAPL", "trigger_price": 140.0, "volume": 100},
        )
        assert r.status_code == 200

    def test_post_stop_profit(self, client_and_mock):
        client, svc = client_and_mock
        svc.set_stop_profit.return_value = "c2"
        r = client.post(
            "/api/v1/gateway/test_key/stop-profit",
            json={"symbol": "AAPL", "trigger_price": 160.0, "volume": 100},
        )
        assert r.status_code == 200

    def test_get_condition_orders(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_condition_orders.return_value = []
        r = client.get("/api/v1/gateway/test_key/condition-orders")
        assert r.status_code == 200

    def test_delete_condition_order(self, client_and_mock):
        client, svc = client_and_mock
        svc.cancel_condition_order.return_value = True
        r = client.delete("/api/v1/gateway/test_key/condition-orders/c1")
        assert r.status_code == 200


# ═══════════════════════════════════════════════════════════════════════════════
# 3. TestBacktraderRouter
# ═══════════════════════════════════════════════════════════════════════════════


class TestBacktraderRouter:
    """Tests for backend/routers/quant/backtrader_router.py (13 endpoints)."""

    @pytest.fixture
    def client_and_mock(self):
        from backend.core.auth import get_current_user
        from backend.routers.quant.backtrader_router import get_backtest_service, router

        mock_service = MagicMock()
        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_current_user] = lambda: FAKE_USER
        app.dependency_overrides[get_backtest_service] = lambda: mock_service
        return TestClient(app), mock_service

    def test_get_strategies(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_strategies.return_value = []
        r = client.get("/api/v1/backtrader/strategies")
        assert r.status_code == 200

    def test_get_library_strategies(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_library_strategies.return_value = []
        r = client.get("/api/v1/backtrader/library-strategies")
        assert r.status_code == 200

    def test_get_history(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_backtest_history.return_value = {"data": {"list": [], "total": 0}}
        r = client.get("/api/v1/backtrader/history")
        assert r.status_code == 200

    def test_post_history(self, client_and_mock):
        client, svc = client_and_mock
        svc.save_backtest_history.return_value = {"id": "h1"}
        r = client.post(
            "/api/v1/backtrader/history",
            json={
                "id": "h1",
                "strategyName": "Test",
                "strategyType": "trend",
                "assetType": "stock",
                "stockCode": "AAPL",
                "stockName": "Apple Inc.",
                "startDate": "2024-01-01",
                "endDate": "2024-12-31",
            },
        )
        assert r.status_code == 200

    def test_get_library_strategy_code(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_library_strategy_code.return_value = {
            "code": "print('hello')",
            "status": None,
        }
        r = client.get("/api/v1/backtrader/library-strategies/test/code")
        assert r.status_code == 200

    def test_get_library_strategy_code_error(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_library_strategy_code.return_value = {
            "status": 404,
            "error": "not found",
        }
        r = client.get("/api/v1/backtrader/library-strategies/missing/code")
        assert r.status_code == 404

    def test_get_indicators(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_indicators.return_value = []
        r = client.get("/api/v1/backtrader/indicators")
        assert r.status_code == 200

    def test_delete_history(self, client_and_mock):
        client, svc = client_and_mock
        svc.delete_backtest_history.return_value = {"deleted": True}
        r = client.delete("/api/v1/backtrader/history/h1")
        assert r.status_code == 200

    def test_post_run(self, client_and_mock):
        client, svc = client_and_mock
        with patch("asyncio.to_thread", new=lambda fn, *a, **kw: {"result": {}}):
            r = client.post("/api/v1/backtrader/run", json=_BASE_BT)
        assert r.status_code == 200

    def test_post_batch_run(self, client_and_mock):
        client, svc = client_and_mock
        with patch("asyncio.to_thread", new=lambda fn, *a, **kw: {"items": [], "total": 0}):
            r = client.post(
                "/api/v1/backtrader/batch-run",
                json={"symbol_list": ["AAPL", "GOOG"], "base_request": _BASE_BT},
            )
        assert r.status_code == 200

    def test_post_optimize(self, client_and_mock):
        client, svc = client_and_mock
        with patch("asyncio.to_thread", new=lambda fn, *a, **kw: {"best": {}, "tested": 10}):
            r = client.post(
                "/api/v1/backtrader/optimize",
                json={
                    "base_request": _BASE_BT,
                    "param_grid": {"fast": [5, 10], "slow": [20, 30]},
                },
            )
        assert r.status_code == 200

    def test_post_upload_csv(self, client_and_mock):
        client, svc = client_and_mock
        svc.upload_csv.return_value = (
            {"filename": "test.csv", "path": "/tmp/test.csv"},
            None,
            200,
        )
        r = client.post(
            "/api/v1/backtrader/upload-csv",
            files={"file": ("test.csv", b"date,open,close\n", "text/csv")},
        )
        assert r.status_code == 200

    def test_post_cancel_task(self, client_and_mock):
        client, svc = client_and_mock
        r = client.post("/api/v1/backtrader/cancel/task1")
        assert r.status_code == 404


# ═══════════════════════════════════════════════════════════════════════════════
# 4. TestMarketDataV2Router
# ═══════════════════════════════════════════════════════════════════════════════


class TestMarketDataV2Router:
    """Tests for backend/routers/market/market_data_v2_router.py (11 endpoints)."""

    @pytest.fixture
    def client_and_mock(self):
        from backend.core.auth import get_current_user
        from backend.routers.market.market_data_v2_router import (
            get_product_service,
            market_product_router,
        )

        mock_service = MagicMock()
        app = FastAPI()
        app.include_router(market_product_router)
        app.dependency_overrides[get_current_user] = lambda: FAKE_USER
        app.dependency_overrides[get_product_service] = lambda: mock_service
        return TestClient(app), mock_service

    def test_get_products(self, client_and_mock):
        client, svc = client_and_mock
        svc.list_products.return_value = {
            "success": True,
            "data": [],
            "total": 0,
            "page": 1,
            "pageSize": 20,
            "totalPages": 0,
        }
        r = client.get("/api/v1/market-data/products")
        assert r.status_code == 200

    def test_get_products_failure(self, client_and_mock):
        client, svc = client_and_mock
        svc.list_products.return_value = {"success": False, "error": "DB down"}
        r = client.get("/api/v1/market-data/products")
        assert r.status_code == 500

    def test_get_distinct_all(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_distinct_options.return_value = {
            "success": True,
            "data": {"categories": ["A", "B"]},
        }
        r = client.get("/api/v1/market-data/distinct-all")
        assert r.status_code == 200

    def test_get_distinct_field(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_distinct_field.return_value = {"success": True, "data": ["A", "B"]}
        r = client.get("/api/v1/market-data/distinct/产地")
        assert r.status_code == 200

    def test_get_statistics(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_statistics.return_value = {"success": True, "data": {"total": 100}}
        r = client.get("/api/v1/market-data/statistics")
        assert r.status_code == 200

    def test_get_aggregated(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_aggregated_data.return_value = {
            "success": True,
            "data": [],
            "total_series": 0,
            "total_points": 0,
            "filters_applied": {},
        }
        r = client.get("/api/v1/market-data/aggregated")
        assert r.status_code == 200

    def test_get_export(self, client_and_mock):
        client, svc = client_and_mock
        svc.export_products.return_value = (iter(["col1,col2\n"]), "export.csv", 0)
        r = client.get("/api/v1/market-data/export")
        assert r.status_code == 200

    def test_post_create_product(self, client_and_mock):
        client, svc = client_and_mock
        from types import SimpleNamespace

        svc.create_product.return_value = SimpleNamespace(success=True, product_id=1, data={"name": "test"}, error=None)
        r = client.post(
            "/api/v1/market-data/products",
            json={"product_name": "test", "factory_number": "F001"},
        )
        assert r.status_code == 200

    def test_post_batch_delete(self, client_and_mock):
        client, svc = client_and_mock
        svc.batch_delete_products.return_value = {
            "success": True,
            "message": "Deleted 1",
        }
        r = client.post("/api/v1/market-data/products/batch-delete", json={"ids": [1]})
        assert r.status_code == 200

    def test_get_product(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_product.return_value = {"id": 1, "productName": "test"}
        r = client.get("/api/v1/market-data/products/1")
        assert r.status_code == 200

    def test_get_product_not_found(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_product.return_value = None
        r = client.get("/api/v1/market-data/products/999")
        assert r.status_code == 404

    def test_put_product(self, client_and_mock):
        client, svc = client_and_mock
        from types import SimpleNamespace

        svc.update_product.return_value = SimpleNamespace(
            success=True,
            product_id=1,
            data={"name": "updated"},
            not_found=False,
            error=None,
        )
        r = client.put(
            "/api/v1/market-data/products/1",
            json={"product_name": "updated"},
        )
        assert r.status_code == 200

    def test_delete_product(self, client_and_mock):
        client, svc = client_and_mock
        from types import SimpleNamespace

        svc.delete_product.return_value = SimpleNamespace(success=True, error=None)
        r = client.delete("/api/v1/market-data/products/1")
        assert r.status_code == 200


# ═══════════════════════════════════════════════════════════════════════════════
# 5. TestPerformanceRouter
# ═══════════════════════════════════════════════════════════════════════════════


class TestPerformanceRouter:
    """Tests for backend/routers/performance/performance_router.py (7 endpoints)."""

    @pytest.fixture
    def client_and_mock(self):
        from backend.core.auth import get_current_user
        from backend.routers.performance.performance_router import (
            get_performance_service,
            router,
        )

        mock_service = MagicMock()
        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_current_user] = lambda: FAKE_USER
        app.dependency_overrides[get_performance_service] = lambda: mock_service
        return TestClient(app), mock_service

    def test_post_report(self, client_and_mock):
        client, svc = client_and_mock
        svc.compute_report.return_value = {"metrics": {}}
        r = client.post(
            "/api/v1/performance/report",
            json={"equity_curve": _EQUITY_CURVE},
        )
        assert r.status_code == 200

    def test_post_rolling(self, client_and_mock):
        client, svc = client_and_mock
        svc.compute_rolling.return_value = {"rolling": []}
        r = client.post(
            "/api/v1/performance/rolling",
            json={"equity_curve": _EQUITY_CURVE, "window": 252},
        )
        assert r.status_code == 200

    def test_post_factor_exposure(self, client_and_mock):
        client, svc = client_and_mock
        svc.compute_factor_exposure.return_value = {"factors": []}
        r = client.post(
            "/api/v1/performance/factor-exposure",
            json={"equity_curve": _EQUITY_CURVE},
        )
        assert r.status_code == 200

    def test_post_capacity(self, client_and_mock):
        client, svc = client_and_mock
        svc.compute_capacity.return_value = {"capacity": {}}
        r = client.post(
            "/api/v1/performance/capacity",
            json={"equity_curve": _EQUITY_CURVE, "trades": []},
        )
        assert r.status_code == 200

    def test_post_round_trip(self, client_and_mock):
        client, svc = client_and_mock
        svc.compute_round_trip.return_value = {"trips": []}
        r = client.post(
            "/api/v1/performance/round-trip",
            json={"equity_curve": _EQUITY_CURVE, "trades": []},
        )
        assert r.status_code == 200

    def test_post_attribution(self, client_and_mock):
        client, svc = client_and_mock
        svc.compute_attribution.return_value = {"attribution": {}}
        r = client.post(
            "/api/v1/performance/attribution",
            json={"equity_curve": _EQUITY_CURVE, "trades": []},
        )
        assert r.status_code == 200

    def test_post_metrics(self, client_and_mock):
        client, svc = client_and_mock
        svc.compute_metrics_only.return_value = {"metrics": {}}
        r = client.post(
            "/api/v1/performance/metrics",
            json={"equity_curve": _EQUITY_CURVE, "window": 252},
        )
        assert r.status_code == 200


# ═══════════════════════════════════════════════════════════════════════════════
# 6. TestRealtimeRouter
# ═══════════════════════════════════════════════════════════════════════════════


class TestRealtimeRouter:
    """Tests for backend/routers/market/realtime_router.py (6 endpoints)."""

    @pytest.fixture
    def client_app(self):
        from backend.core.auth import get_current_user
        from backend.routers.market.realtime_router import router

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_current_user] = lambda: FAKE_USER
        return TestClient(app)

    def test_subscribe_ticks(self, client_app):
        r = client_app.post(
            "/api/v1/realtime/ticks/subscribe",
            params={"user_id": "u1"},
            json={"symbols": ["BTC/USDT"], "broker_id": "default"},
        )
        assert r.status_code == 200
        assert r.json()["status"] == "subscribed"

    def test_unsubscribe_ticks(self, client_app):
        r = client_app.post(
            "/api/v1/realtime/ticks/unsubscribe",
            params={"user_id": "u1"},
            json={"symbols": ["BTC/USDT"], "broker_id": "default"},
        )
        assert r.status_code == 200
        assert r.json()["status"] == "unsubscribed"

    def test_get_ticks(self, client_app):
        client_app.post(
            "/api/v1/realtime/ticks/subscribe",
            params={"user_id": "u2"},
            json={"symbols": ["BTC/USDT"], "broker_id": "default"},
        )
        r = client_app.get("/api/v1/realtime/ticks", params={"user_id": "u2"})
        assert r.status_code == 200
        assert "ticks" in r.json()

    def test_get_ticks_batch(self, client_app):
        r = client_app.get(
            "/api/v1/realtime/ticks/batch",
            params={"symbols": "BTC/USDT,ETH/USDT", "user_id": "u3"},
        )
        assert r.status_code == 200
        assert len(r.json()["ticks"]) == 2

    def test_get_historical_ticks(self, client_app):
        r = client_app.get(
            "/api/v1/realtime/ticks/historical",
            params={
                "symbol": "BTC/USDT",
                "start_date": "2024-01-01",
                "end_date": "2024-01-10",
                "frequency": "1d",
                "user_id": "u4",
            },
        )
        assert r.status_code == 200
        assert "ticks" in r.json()

    def test_get_historical_ticks_bad_date(self, client_app):
        r = client_app.get(
            "/api/v1/realtime/ticks/historical",
            params={
                "symbol": "BTC/USDT",
                "start_date": "not-a-date",
                "end_date": "2024-01-10",
                "frequency": "1d",
                "user_id": "u4",
            },
        )
        assert r.status_code == 400

    def test_get_ticks_single_symbol(self, client_app):
        r = client_app.get(
            "/api/v1/realtime/ticks",
            params={"symbol": "AAPL", "user_id": "u5"},
        )
        assert r.status_code == 200


# ═══════════════════════════════════════════════════════════════════════════════
# 7. TestDrillDownRouter (REMOVED: backend.routers.system.drill_down 已删除)
#    完整备份见 _backup/tests/test_routers_coverage_boost.py
# ═══════════════════════════════════════════════════════════════════════════════


class _RemovedTestDrillDownRouter:
    """Tests for backend/routers/system/drill_down.py (7 endpoints). [REMOVED]"""

    @pytest.fixture
    def client_app(self):
        from backend.core.auth import get_current_user
        from backend.routers.system.drill_down import router

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_current_user] = lambda: FAKE_USER
        return TestClient(app)

    def test_get_hierarchies(self, client_app):
        r = client_app.get("/hierarchies")
        assert r.status_code == 200

    def test_get_top_level(self, client_app):
        r = client_app.get("/top-level", params={"hierarchy_type": "业务维度"})
        assert r.status_code == 200

    def test_get_drill(self, client_app):
        r = client_app.get(
            "/drill",
            params={"current_level": "category", "hierarchy_type": "业务维度"},
        )
        assert r.status_code == 200

    def test_get_drill_up(self, client_app):
        r = client_app.get(
            "/drill-up",
            params={"current_level": "category", "hierarchy_type": "业务维度"},
        )
        assert r.status_code == 200

    def test_get_breadcrumb(self, client_app):
        r = client_app.get(
            "/breadcrumb",
            params={
                "current_level": "category",
                "filters": _json.dumps({"category": "A"}),
                "hierarchy_type": "业务维度",
            },
        )
        assert r.status_code == 200

    def test_get_multi_dimension(self, client_app):
        r = client_app.get(
            "/multi-dimension",
            params={"dimensions": "category,subcategory", "target_field": "weight"},
        )
        assert r.status_code == 200

    def test_get_breadcrumb_bad_json(self, client_app):
        r = client_app.get(
            "/breadcrumb",
            params={
                "current_level": "category",
                "filters": "not-json",
                "hierarchy_type": "业务维度",
            },
        )
        assert r.status_code == 400


# ═══════════════════════════════════════════════════════════════════════════════
# 8. TestHealthRouter
# ═══════════════════════════════════════════════════════════════════════════════


class TestHealthRouter:
    """Tests for backend/routers/system/health.py (3 endpoints)."""

    @pytest.fixture
    def client_app(self):
        from backend.core.app_state import get_cache_manager
        from backend.routers.system.health import router

        mock_cache = MagicMock()
        mock_cache.enabled = False
        mock_cache.get_stats.return_value = {
            "l1": {"size": 0, "hit_rate": 0.0},
            "l2": {"available": False, "size": 0},
        }

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_cache_manager] = lambda: mock_cache
        return TestClient(app)

    def test_liveness(self, client_app):
        r = client_app.get("/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

    def test_readiness(self, client_app):
        r = client_app.get("/ready")
        assert r.status_code in (200, 503)

    def test_full_health(self, client_app):
        r = client_app.get("/full")
        assert r.status_code == 200
        assert "status" in r.json()
        assert "components" in r.json()


# ═══════════════════════════════════════════════════════════════════════════════
# 9. TestCacheRouter
# ═══════════════════════════════════════════════════════════════════════════════


class TestCacheRouter:
    """Tests for backend/routers/system/cache.py (7 endpoints)."""

    @pytest.fixture
    def client_app(self):
        from backend.core.app_state import get_cache_manager
        from backend.core.auth import get_current_super_user
        from backend.routers.system.cache import protected_router, public_router

        mock_cache = MagicMock()
        mock_cache.enabled = True
        mock_cache.get_stats.return_value = {
            "l1": {"size": 0, "hit_rate": 0.0},
            "l2": {"available": False, "size": 0},
        }

        app = FastAPI()
        app.include_router(public_router)
        app.include_router(protected_router)
        app.dependency_overrides[get_cache_manager] = lambda: mock_cache
        app.dependency_overrides[get_current_super_user] = lambda: FAKE_USER
        return TestClient(app)

    def test_public_health(self, client_app):
        r = client_app.get("/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

    def test_get_stats(self, client_app):
        r = client_app.get("/stats")
        assert r.status_code == 200

    def test_get_ttl_profiles(self, client_app):
        r = client_app.get("/ttl-profiles")
        assert r.status_code == 200

    def test_delete_clear(self, client_app):
        r = client_app.delete("/clear")
        assert r.status_code == 200

    def test_delete_clear_namespace(self, client_app):
        r = client_app.delete("/clear-namespace", params={"namespace": "test:"})
        assert r.status_code == 200

    def test_post_batch_get(self, client_app):
        r = client_app.post("/batch-get", json={"keys": ["a", "b"]})
        assert r.status_code == 200

    def test_post_batch_set(self, client_app):
        r = client_app.post("/batch-set", json={"mapping": {"a": 1, "b": 2}})
        assert r.status_code == 200


# ═══════════════════════════════════════════════════════════════════════════════
# 10. TestMetricsRouter
# ═══════════════════════════════════════════════════════════════════════════════


class TestMetricsRouter:
    """Tests for backend/routers/system/metrics_router.py (1 endpoint)."""

    @pytest.fixture
    def client_app(self):
        from backend.core.app_state import get_cache_manager
        from backend.core.auth import get_current_user
        from backend.routers.system.metrics_router import router

        mock_cache = MagicMock()
        mock_cache.enabled = False

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_cache_manager] = lambda: mock_cache
        app.dependency_overrides[get_current_user] = lambda: FAKE_USER
        return TestClient(app)

    def test_get_metrics(self, client_app):
        r = client_app.get("/metrics")
        assert r.status_code == 200


# ═══════════════════════════════════════════════════════════════════════════════
# 11. TestFactorRouter
# ═══════════════════════════════════════════════════════════════════════════════


class TestFactorRouter:
    """Tests for backend/routers/quant/factor_router.py (10 endpoints)."""

    @pytest.fixture
    def client_and_mock(self):
        from backend.core.auth import get_current_user
        from backend.routers.quant.factor_router import get_factor_service, router

        mock_service = MagicMock()
        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_current_user] = lambda: FAKE_USER
        app.dependency_overrides[get_factor_service] = lambda: mock_service
        return TestClient(app), mock_service

    # shared factor payloads that match the Pydantic schemas
    _PRICE_ITEM = {"date": "2024-01-01", "asset": "AAPL", "close": 150.0}
    _FACTOR_ITEM = {"date": "2024-01-01", "asset": "AAPL", "factor": 0.05}
    _MULTI_FACTOR = {
        "name": "momentum",
        "factors": [_FACTOR_ITEM],
        "weight": 1.0,
    }

    def test_get_catalog(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_factor_catalog.return_value = []
        r = client.get("/api/v1/factor/catalog")
        assert r.status_code == 200

    def test_get_status(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_engine_status.return_value = {"alphalens_available": True}
        r = client.get("/api/v1/factor/status")
        assert r.status_code == 200

    def test_get_demo(self, client_and_mock):
        client, svc = client_and_mock
        svc.get_demo_data.return_value = {"n_prices": 100, "n_assets": 20}
        r = client.get("/api/v1/factor/demo")
        assert r.status_code == 200

    def test_post_real_factor_series(self, client_and_mock):
        client, svc = client_and_mock
        svc.run_real_factor_series.return_value = {
            "symbols": ["AAPL", "GOOG"],
            "n_peers": 5,
        }
        r = client.post(
            "/api/v1/factor/real-factor-series",
            json={
                "symbols": ["AAPL", "GOOG"],
                "factor_name": "momentum",
            },
        )
        assert r.status_code == 200

    def test_post_tear_sheet(self, client_and_mock):
        client, svc = client_and_mock
        svc.run_tear_sheet.return_value = {"ic_stats": {}}
        r = client.post(
            "/api/v1/factor/tear-sheet",
            json={
                "prices": [self._PRICE_ITEM],
                "factors": [self._FACTOR_ITEM],
                "quantiles": 5,
                "periods": [1, 5, 10],
            },
        )
        assert r.status_code == 200

    def test_post_single(self, client_and_mock):
        client, svc = client_and_mock
        svc.run_single_tear_sheet.return_value = {
            "n_peers": 5,
            "ic_stats": {},
        }
        r = client.post(
            "/api/v1/factor/single",
            json={
                "symbol": "AAPL",
                "factor_name": "momentum",
            },
        )
        assert r.status_code == 200

    def test_post_multi_factor(self, client_and_mock):
        client, svc = client_and_mock
        svc.run_multi_factor_analysis.return_value = {"composite_ic": {}}
        r = client.post(
            "/api/v1/factor/multi-factor",
            json={
                "prices": [self._PRICE_ITEM],
                "factors": [
                    self._MULTI_FACTOR,
                    {
                        "name": "value",
                        "factors": [{"date": "2024-01-01", "asset": "AAPL", "factor": 0.02}],
                        "weight": 1.0,
                    },
                ],
                "method": "equal",
            },
        )
        assert r.status_code == 200

    def test_post_correlation(self, client_and_mock):
        client, svc = client_and_mock
        svc.run_correlation_analysis.return_value = {
            "factor_ids": ["f1", "f2"],
            "sample_size": 100,
            "matrix": [[1, 0.5], [0.5, 1]],
        }
        r = client.post(
            "/api/v1/factor/correlation",
            json={
                "factors": [
                    self._MULTI_FACTOR,
                    {
                        "name": "value",
                        "factors": [{"date": "2024-01-01", "asset": "AAPL", "factor": 0.02}],
                    },
                ],
                "method": "spearman",
            },
        )
        assert r.status_code == 200

    def test_post_export_pdf(self, client_and_mock):
        client, svc = client_and_mock
        svc.export_factor_pdf.return_value = {"url": "https://example.com/report.pdf"}
        r = client.post(
            "/api/v1/factor/export/pdf",
            json={
                "factor_name": "momentum",
                "symbol": "AAPL",
                "period": "1y",
            },
        )
        assert r.status_code == 200

    def test_post_unified_single(self, client_and_mock):
        client, svc = client_and_mock
        svc.run_single_tear_sheet.return_value = {
            "n_peers": 5,
            "ic_stats": {},
        }
        r = client.post(
            "/api/v1/factor/analyze",
            json={
                "mode": "single",
                "symbol": "AAPL",
                "factor_name": "momentum",
            },
        )
        assert r.status_code == 200

    def test_post_unified_multi(self, client_and_mock):
        client, svc = client_and_mock
        svc.run_multi_factor_analysis.return_value = {"composite_ic": {}}
        r = client.post(
            "/api/v1/factor/analyze",
            json={
                "mode": "multi",
                "prices": [self._PRICE_ITEM],
                "factors": [
                    self._MULTI_FACTOR,
                    {
                        "name": "value",
                        "factors": [{"date": "2024-01-01", "asset": "AAPL", "factor": 0.02}],
                    },
                ],
                "method": "equal",
            },
        )
        assert r.status_code == 200

    def test_post_unified_correlation(self, client_and_mock):
        client, svc = client_and_mock
        svc.run_correlation_analysis.return_value = {
            "factor_ids": ["f1"],
            "sample_size": 1,
            "matrix": [[1]],
        }
        r = client.post(
            "/api/v1/factor/analyze",
            json={
                "mode": "correlation",
                "factors": [
                    self._MULTI_FACTOR,
                    {
                        "name": "value",
                        "factors": [{"date": "2024-01-01", "asset": "AAPL", "factor": 0.02}],
                    },
                ],
            },
        )
        assert r.status_code == 200

    def test_post_unified_bad_mode(self, client_and_mock):
        client, svc = client_and_mock
        r = client.post("/api/v1/factor/analyze", json={"mode": "invalid"})
        assert r.status_code in (400, 422)
