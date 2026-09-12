"""
EasyXT 路由器覆盖率提升测试
============================
覆盖所有 6 个 EasyXT 路由模块：trade, derivatives, market, analysis, financial, paper
共 61 个端点，全面 mock 外部依赖。
"""

from unittest.mock import MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

pytestmark = pytest.mark.skip(reason="xtquant requires XTT client, segfaults in headless/test env")

# ══════════════════════════════════════════════════════════════════════════════
# 1. Trade Router (28 endpoints)
# ══════════════════════════════════════════════════════════════════════════════


class TestTradeRouter:
    """测试 trade.py 路由 - 实盘交易、高级交易、龙虎榜、资金流向、板块数据"""

    @pytest.fixture
    def app(self):
        from backend.src.apps.system.api.easyxt.trade import router

        app = FastAPI()
        app.include_router(router, prefix="/api/v1/easyxt")
        return TestClient(app)

    @pytest.fixture(autouse=True)
    def mock_client(self):
        mc = MagicMock()
        mc._trade.is_connected = True
        mc.get_account.return_value = {"cash": 100000}
        mc.get_positions.return_value = [{"symbol": "000001.SZ", "volume": 100}]
        mc.buy.return_value = "ORDER_001"
        mc.sell.return_value = "ORDER_002"
        mc.batch_order.return_value = [{"order_id": "O1", "success": True}]
        mc.cancel_order.return_value = True
        mc.set_stop_loss.return_value = "COND_1"
        mc.set_stop_profit.return_value = "COND_2"
        mc.set_trailing_stop.return_value = "COND_3"
        mc.get_condition_orders.return_value = [{"id": "c1"}]
        mc.cancel_condition_order.return_value = True
        mc.get_account_detailed.return_value = {"cash": 100000, "details": True}
        mc.get_positions_detailed.return_value = [{"symbol": "000001.SZ", "detail": True}]
        mc.get_today_trades.return_value = [{"trade_id": "T1"}]
        with patch("backend.src.apps.system.api.easyxt.trade.get_easyxt_client", return_value=mc):
            yield mc

    # ── 实盘交易 ──────────────────────────────────────────────────────────

    def test_init_trade_success(self, app, mock_client):
        mock_client.init_trade.return_value = True
        r = app.post("/api/v1/easyxt/trade/init", json={"path": "/qmt", "account_id": "ACC001"})
        assert r.status_code == 200
        assert r.json()["data"]["connected"] is True

    def test_init_trade_failure(self, app, mock_client):
        mock_client.init_trade.return_value = False
        r = app.post("/api/v1/easyxt/trade/init", json={"path": "/qmt", "account_id": "ACC001"})
        assert r.status_code == 200
        assert r.json()["data"]["connected"] is False

    def test_init_trade_exception(self, app, mock_client):
        mock_client.init_trade.side_effect = Exception("fail")
        r = app.post("/api/v1/easyxt/trade/init", json={"path": "/qmt", "account_id": "ACC001"})
        assert r.status_code == 500

    def test_connect_qmt_success(self, app, mock_client):
        mock_client.init_trade.return_value = True
        r = app.post("/api/v1/easyxt/trade/connect", json={"path": "/qmt", "account_id": "ACC001"})
        assert r.status_code == 200
        assert r.json()["data"]["connected"] is True

    def test_connect_qmt_failure(self, app, mock_client):
        mock_client.init_trade.return_value = False
        r = app.post("/api/v1/easyxt/trade/connect", json={"path": "/qmt", "account_id": "ACC001"})
        assert r.status_code == 200
        assert r.json()["data"]["connected"] is False

    def test_connect_qmt_exception(self, app, mock_client):
        mock_client.init_trade.side_effect = Exception("conn fail")
        r = app.post("/api/v1/easyxt/trade/connect", json={"path": "/qmt", "account_id": "ACC001"})
        assert r.status_code == 200
        assert r.json()["data"]["connected"] is False

    def test_disconnect_qmt(self, app, mock_client):
        r = app.post("/api/v1/easyxt/trade/disconnect")
        assert r.status_code == 200
        assert r.json()["data"]["connected"] is False

    def test_disconnect_qmt_no_trade_attr(self, app, mock_client):
        del mock_client._trade
        r = app.post("/api/v1/easyxt/trade/disconnect")
        assert r.status_code == 200

    def test_simulation_default(self, app):
        r = app.post("/api/v1/easyxt/trade/simulation")
        assert r.status_code == 200
        data = r.json()["data"]
        assert data["account_type"] == "simulation"
        assert data["available_cash"] == 1000000.0

    def test_simulation_with_capital(self, app):
        r = app.post("/api/v1/easyxt/trade/simulation", json={"initial_capital": 500000.0})
        assert r.status_code == 200
        assert r.json()["data"]["available_cash"] == 500000.0

    def test_get_account(self, app):
        r = app.get("/api/v1/easyxt/trade/account")
        assert r.status_code == 200
        assert r.json()["data"]["cash"] == 100000

    def test_get_account_not_connected(self, app, mock_client):
        mock_client._trade.is_connected = False
        r = app.get("/api/v1/easyxt/trade/account")
        assert r.status_code == 400

    def test_get_positions(self, app):
        r = app.get("/api/v1/easyxt/trade/positions")
        assert r.status_code == 200
        assert len(r.json()["data"]) == 1

    def test_get_positions_not_connected(self, app, mock_client):
        mock_client._trade.is_connected = False
        r = app.get("/api/v1/easyxt/trade/positions")
        assert r.status_code == 400

    def test_buy_success(self, app):
        r = app.post("/api/v1/easyxt/trade/buy", json={"symbol": "000001.SZ", "volume": 100})
        assert r.status_code == 200
        assert r.json()["data"]["order_id"] == "ORDER_001"

    def test_buy_not_connected(self, app, mock_client):
        mock_client._trade.is_connected = False
        r = app.post("/api/v1/easyxt/trade/buy", json={"symbol": "000001.SZ", "volume": 100})
        assert r.status_code == 400

    def test_buy_exception(self, app, mock_client):
        mock_client.buy.side_effect = Exception("buy fail")
        r = app.post("/api/v1/easyxt/trade/buy", json={"symbol": "000001.SZ", "volume": 100})
        assert r.status_code == 500

    def test_sell_success(self, app):
        r = app.post("/api/v1/easyxt/trade/sell", json={"symbol": "000001.SZ", "volume": 100})
        assert r.status_code == 200
        assert r.json()["data"]["order_id"] == "ORDER_002"

    def test_sell_not_connected(self, app, mock_client):
        mock_client._trade.is_connected = False
        r = app.post("/api/v1/easyxt/trade/sell", json={"symbol": "000001.SZ", "volume": 100})
        assert r.status_code == 400

    def test_sell_exception(self, app, mock_client):
        mock_client.sell.side_effect = Exception("sell fail")
        r = app.post("/api/v1/easyxt/trade/sell", json={"symbol": "000001.SZ", "volume": 100})
        assert r.status_code == 500

    def test_batch_order_success(self, app):
        r = app.post("/api/v1/easyxt/trade/batch", json={"orders": [{"symbol": "000001.SZ", "volume": 100}]})
        assert r.status_code == 200
        assert len(r.json()["data"]["results"]) == 1

    def test_batch_order_not_connected(self, app, mock_client):
        mock_client._trade.is_connected = False
        r = app.post("/api/v1/easyxt/trade/batch", json={"orders": []})
        assert r.status_code == 400

    def test_cancel_order_success(self, app):
        r = app.post("/api/v1/easyxt/trade/cancel/123")
        assert r.status_code == 200
        assert r.json()["data"]["success"] is True

    def test_cancel_order_not_connected(self, app, mock_client):
        mock_client._trade.is_connected = False
        r = app.post("/api/v1/easyxt/trade/cancel/123")
        assert r.status_code == 400

    # ── 高级交易 ──────────────────────────────────────────────────────────

    def test_set_condition_order_stop_loss(self, app):
        r = app.post(
            "/api/v1/easyxt/advanced/condition-order",
            json={"symbol": "000001.SZ", "trigger_price": 10.0, "volume": 100, "condition_type": "stop_loss"},
        )
        assert r.status_code == 200
        assert r.json()["data"]["condition_id"] == "COND_1"

    def test_set_condition_order_stop_profit(self, app):
        r = app.post(
            "/api/v1/easyxt/advanced/condition-order",
            json={"symbol": "000001.SZ", "trigger_price": 20.0, "volume": 100, "condition_type": "stop_profit"},
        )
        assert r.status_code == 200
        assert r.json()["data"]["condition_id"] == "COND_2"

    def test_set_condition_order_trailing_stop(self, app):
        r = app.post(
            "/api/v1/easyxt/advanced/condition-order",
            json={
                "symbol": "000001.SZ",
                "trigger_price": 15.0,
                "volume": 100,
                "condition_type": "trailing_stop",
                "trailing_pct": 0.08,
            },
        )
        assert r.status_code == 200
        assert r.json()["data"]["condition_id"] == "COND_3"

    def test_set_condition_order_invalid_type(self, app):
        r = app.post(
            "/api/v1/easyxt/advanced/condition-order",
            json={"symbol": "000001.SZ", "trigger_price": 10.0, "volume": 100, "condition_type": "invalid"},
        )
        assert r.status_code == 400

    def test_set_condition_order_not_connected(self, app, mock_client):
        mock_client._trade.is_connected = False
        r = app.post(
            "/api/v1/easyxt/advanced/condition-order",
            json={"symbol": "000001.SZ", "trigger_price": 10.0, "volume": 100},
        )
        assert r.status_code == 400

    def test_get_condition_orders(self, app):
        r = app.get("/api/v1/easyxt/advanced/condition-orders")
        assert r.status_code == 200
        assert len(r.json()["data"]) == 1

    def test_get_condition_orders_with_symbol(self, app):
        r = app.get("/api/v1/easyxt/advanced/condition-orders", params={"symbol": "000001.SZ"})
        assert r.status_code == 200

    def test_get_condition_orders_not_connected(self, app, mock_client):
        mock_client._trade.is_connected = False
        r = app.get("/api/v1/easyxt/advanced/condition-orders")
        assert r.status_code == 400

    def test_cancel_condition_order_success(self, app):
        r = app.delete("/api/v1/easyxt/advanced/condition-order/c1")
        assert r.status_code == 200
        assert r.json()["data"]["success"] is True

    def test_cancel_condition_order_not_connected(self, app, mock_client):
        mock_client._trade.is_connected = False
        r = app.delete("/api/v1/easyxt/advanced/condition-order/c1")
        assert r.status_code == 400

    def test_get_account_detailed(self, app):
        r = app.get("/api/v1/easyxt/advanced/account-detailed")
        assert r.status_code == 200
        assert r.json()["data"]["details"] is True

    def test_get_account_detailed_not_connected(self, app, mock_client):
        mock_client._trade.is_connected = False
        r = app.get("/api/v1/easyxt/advanced/account-detailed")
        assert r.status_code == 400

    def test_get_positions_detailed(self, app):
        r = app.get("/api/v1/easyxt/advanced/positions-detailed")
        assert r.status_code == 200
        assert len(r.json()["data"]) == 1

    def test_get_positions_detailed_not_connected(self, app, mock_client):
        mock_client._trade.is_connected = False
        r = app.get("/api/v1/easyxt/advanced/positions-detailed")
        assert r.status_code == 400

    def test_get_today_trades(self, app):
        r = app.get("/api/v1/easyxt/advanced/today-trades")
        assert r.status_code == 200
        assert len(r.json()["data"]) == 1

    def test_get_today_trades_not_connected(self, app, mock_client):
        mock_client._trade.is_connected = False
        r = app.get("/api/v1/easyxt/advanced/today-trades")
        assert r.status_code == 400

    def test_set_risk_params(self, app):
        r = app.post(
            "/api/v1/easyxt/advanced/risk-params",
            params={"max_single_order_value": 200000, "max_daily_loss": 10000, "max_position_pct": 0.5},
        )
        assert r.status_code == 200
        assert r.json()["message"] == "风控参数已设置"

    def test_set_risk_params_not_connected(self, app, mock_client):
        mock_client._trade.is_connected = False
        r = app.post("/api/v1/easyxt/advanced/risk-params")
        assert r.status_code == 400

    def test_set_risk_params_exception(self, app, mock_client):
        mock_client.set_risk_params.side_effect = Exception("risk fail")
        r = app.post("/api/v1/easyxt/advanced/risk-params")
        assert r.status_code == 500

    # ── 龙虎榜（延迟导入 mock） ───────────────────────────────────────────

    def test_get_dragon_tiger_list(self, app):
        mock_dt = MagicMock()
        mock_dt.get_daily_list.return_value = [{"stock": "000001.SZ"}]
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.dragon_tiger.get_dragon_tiger",
            return_value=mock_dt,
        ):
            r = app.get("/api/v1/easyxt/market/dragon-tiger")
        assert r.status_code == 200
        assert r.json()["count"] == 1

    def test_get_dragon_tiger_list_with_date(self, app):
        mock_dt = MagicMock()
        mock_dt.get_daily_list.return_value = []
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.dragon_tiger.get_dragon_tiger",
            return_value=mock_dt,
        ):
            r = app.get("/api/v1/easyxt/market/dragon-tiger", params={"date": "2025-01-01"})
        assert r.status_code == 200
        assert r.json()["count"] == 0

    def test_get_dragon_tiger_list_exception(self, app):
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.dragon_tiger.get_dragon_tiger",
            side_effect=Exception("err"),
        ):
            r = app.get("/api/v1/easyxt/market/dragon-tiger")
        assert r.status_code == 200
        assert r.json()["data"] == []

    def test_get_stock_dragon_tiger_history(self, app):
        mock_dt = MagicMock()
        mock_dt.get_stock_history.return_value = [{"date": "2025-01-01"}]
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.dragon_tiger.get_dragon_tiger",
            return_value=mock_dt,
        ):
            r = app.get("/api/v1/easyxt/market/dragon-tiger/history", params={"symbol": "000001.SZ"})
        assert r.status_code == 200
        assert r.json()["count"] == 1

    def test_get_stock_dragon_tiger_history_with_dates(self, app):
        mock_dt = MagicMock()
        mock_dt.get_stock_history.return_value = []
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.dragon_tiger.get_dragon_tiger",
            return_value=mock_dt,
        ):
            r = app.get(
                "/api/v1/easyxt/market/dragon-tiger/history",
                params={"symbol": "000001.SZ", "start_date": "2025-01-01", "end_date": "2025-12-31", "count": 5},
            )
        assert r.status_code == 200

    def test_get_stock_dragon_tiger_history_exception(self, app):
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.dragon_tiger.get_dragon_tiger",
            side_effect=Exception("err"),
        ):
            r = app.get("/api/v1/easyxt/market/dragon-tiger/history", params={"symbol": "000001.SZ"})
        assert r.status_code == 200
        assert r.json()["data"] == []

    def test_get_institutional_rank(self, app):
        mock_dt = MagicMock()
        mock_dt.get_institutional_rank.return_value = [{"name": "机构A"}]
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.dragon_tiger.get_dragon_tiger",
            return_value=mock_dt,
        ):
            r = app.get("/api/v1/easyxt/market/dragon-tiger/institutional-rank")
        assert r.status_code == 200
        assert r.json()["count"] == 1

    def test_get_institutional_rank_exception(self, app):
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.dragon_tiger.get_dragon_tiger",
            side_effect=Exception("err"),
        ):
            r = app.get("/api/v1/easyxt/market/dragon-tiger/institutional-rank")
        assert r.status_code == 200
        assert r.json()["data"] == []

    def test_get_broker_rank(self, app):
        mock_dt = MagicMock()
        mock_dt.get_broker_rank.return_value = [{"name": "营业部A"}]
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.dragon_tiger.get_dragon_tiger",
            return_value=mock_dt,
        ):
            r = app.get("/api/v1/easyxt/market/dragon-tiger/broker-rank")
        assert r.status_code == 200
        assert r.json()["count"] == 1

    def test_get_broker_rank_exception(self, app):
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.dragon_tiger.get_dragon_tiger",
            side_effect=Exception("err"),
        ):
            r = app.get("/api/v1/easyxt/market/dragon-tiger/broker-rank")
        assert r.status_code == 200
        assert r.json()["data"] == []

    # ── 资金流向 ──────────────────────────────────────────────────────────

    def test_get_stock_money_flow(self, app):
        mock_mf = MagicMock()
        mock_mf.get_stock_money_flow.return_value = {"net_amount": 50000}
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.money_flow.get_money_flow", return_value=mock_mf
        ):
            r = app.get("/api/v1/easyxt/market/money-flow", params={"symbol": "000001.SZ"})
        assert r.status_code == 200
        assert r.json()["data"]["net_amount"] == 50000

    def test_get_stock_money_flow_exception(self, app):
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.money_flow.get_money_flow",
            side_effect=Exception("err"),
        ):
            r = app.get("/api/v1/easyxt/market/money-flow", params={"symbol": "000001.SZ"})
        assert r.status_code == 200
        assert r.json()["data"] is None

    def test_get_market_money_flow(self, app):
        mock_mf = MagicMock()
        mock_mf.get_market_money_flow.return_value = {"total": 100000}
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.money_flow.get_money_flow", return_value=mock_mf
        ):
            r = app.get("/api/v1/easyxt/market/money-flow/market")
        assert r.status_code == 200
        assert r.json()["data"]["total"] == 100000

    def test_get_market_money_flow_exception(self, app):
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.money_flow.get_money_flow",
            side_effect=Exception("err"),
        ):
            r = app.get("/api/v1/easyxt/market/money-flow/market")
        assert r.status_code == 200
        assert r.json()["data"] is None

    def test_get_main_force_rank(self, app):
        mock_mf = MagicMock()
        mock_mf.get_main_force_flow.return_value = [{"symbol": "000001.SZ"}]
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.money_flow.get_money_flow", return_value=mock_mf
        ):
            r = app.get("/api/v1/easyxt/market/money-flow/main-force-rank", params={"top_n": 5})
        assert r.status_code == 200
        assert r.json()["count"] == 1

    def test_get_main_force_rank_exception(self, app):
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.money_flow.get_money_flow",
            side_effect=Exception("err"),
        ):
            r = app.get("/api/v1/easyxt/market/money-flow/main-force-rank")
        assert r.status_code == 200
        assert r.json()["data"] == []

    # ── 板块数据 ──────────────────────────────────────────────────────────

    def test_get_all_sectors(self, app):
        mock_sd = MagicMock()
        mock_sd.get_all_sectors.return_value = [{"name": "AI"}]
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.sector_data.get_sector_data", return_value=mock_sd
        ):
            r = app.get("/api/v1/easyxt/market/sectors")
        assert r.status_code == 200
        assert r.json()["count"] == 1

    def test_get_all_sectors_by_type(self, app):
        mock_sd = MagicMock()
        mock_sd.get_all_sectors.return_value = []
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.sector_data.get_sector_data", return_value=mock_sd
        ):
            r = app.get("/api/v1/easyxt/market/sectors", params={"sector_type": "concept"})
        assert r.status_code == 200

    def test_get_all_sectors_exception(self, app):
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.sector_data.get_sector_data",
            side_effect=Exception("err"),
        ):
            r = app.get("/api/v1/easyxt/market/sectors")
        assert r.status_code == 200
        assert r.json()["data"] == []

    def test_get_sector_stocks(self, app):
        mock_sd = MagicMock()
        mock_sd.get_sector_stocks.return_value = [{"symbol": "000001.SZ"}]
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.sector_data.get_sector_data", return_value=mock_sd
        ):
            r = app.get("/api/v1/easyxt/market/sector/stocks", params={"sector_name": "AI"})
        assert r.status_code == 200
        assert r.json()["count"] == 1

    def test_get_sector_stocks_exception(self, app):
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.sector_data.get_sector_data",
            side_effect=Exception("err"),
        ):
            r = app.get("/api/v1/easyxt/market/sector/stocks", params={"sector_name": "AI"})
        assert r.status_code == 200
        assert r.json()["data"] == []

    def test_get_hot_sectors(self, app):
        mock_sd = MagicMock()
        mock_sd.get_hot_sectors.return_value = [{"name": "AI", "rank": 1}]
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.sector_data.get_sector_data", return_value=mock_sd
        ):
            r = app.get("/api/v1/easyxt/market/sector/hot", params={"top_n": 5})
        assert r.status_code == 200
        assert r.json()["count"] == 1

    def test_get_hot_sectors_exception(self, app):
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.sector_data.get_sector_data",
            side_effect=Exception("err"),
        ):
            r = app.get("/api/v1/easyxt/market/sector/hot")
        assert r.status_code == 200
        assert r.json()["data"] == []

    def test_get_industry_rank(self, app):
        mock_sd = MagicMock()
        mock_sd.get_industry_change_rank.return_value = [{"name": "银行", "pct": 2.5}]
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.sector_data.get_sector_data", return_value=mock_sd
        ):
            r = app.get("/api/v1/easyxt/market/sector/industry-rank", params={"top_n": 10})
        assert r.status_code == 200
        assert r.json()["count"] == 1

    def test_get_industry_rank_exception(self, app):
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.sector_data.get_sector_data",
            side_effect=Exception("err"),
        ):
            r = app.get("/api/v1/easyxt/market/sector/industry-rank")
        assert r.status_code == 200
        assert r.json()["data"] == []


# ══════════════════════════════════════════════════════════════════════════════
# 2. Derivatives Router (13 endpoints)
# ══════════════════════════════════════════════════════════════════════════════


class TestDerivativesRouter:
    """测试 derivatives.py 路由 - 期货、期权数据"""

    @pytest.fixture
    def app(self):
        from backend.src.apps.system.api.easyxt.derivatives import router

        app = FastAPI()
        app.include_router(router, prefix="/api/v1/easyxt")
        return TestClient(app)

    @pytest.fixture(autouse=True)
    def mock_client(self):
        mc = MagicMock()
        mc._trade.is_connected = True
        mc.get_futures_list.return_value = [{"code": "IF2506"}]
        mc.get_futures_quote.return_value = {"IF2506": {"price": 3500}}
        mc.get_futures_kline.return_value = [{"date": "2025-01-01", "close": 3500}]
        mc.get_futures_positions.return_value = [{"code": "IF2506", "volume": 1}]
        mc.buy_futures.return_value = "F_ORDER_1"
        mc.cancel_futures_order.return_value = True
        mc.get_option_underlying_list.return_value = ["510300.XSHG"]
        mc.get_option_list.return_value = [{"code": "10003251"}]
        mc.get_option_quote.return_value = {"10003251": {"price": 0.5}}
        mc.get_option_kline.return_value = [{"date": "2025-01-01", "close": 0.5}]
        mc.get_option_positions.return_value = [{"code": "10003251", "volume": 10}]
        mc.buy_option.return_value = "OPT_ORDER_1"
        mc.cancel_option_order.return_value = True
        with (
            patch("backend.src.apps.system.api.easyxt.derivatives.get_easyxt_client", return_value=mc),
            patch("backend.src.apps.system.api.easyxt.derivatives._resolve_source", return_value=None),
        ):
            yield mc

    # ── 期货 ──────────────────────────────────────────────────────────────

    def test_get_futures_list(self, app):
        r = app.get("/api/v1/easyxt/futures/list")
        assert r.status_code == 200
        assert r.json()["count"] == 1

    def test_get_futures_list_with_category(self, app):
        r = app.get("/api/v1/easyxt/futures/list", params={"category": "SHFE"})
        assert r.status_code == 200

    def test_get_futures_list_exception(self, app, mock_client):
        mock_client.get_futures_list.side_effect = Exception("fail")
        r = app.get("/api/v1/easyxt/futures/list")
        assert r.status_code == 200
        assert r.json()["data"] == []

    def test_get_futures_quote(self, app):
        r = app.get("/api/v1/easyxt/futures/quote", params={"symbols": "IF2506,IC2506"})
        assert r.status_code == 200

    def test_get_futures_quote_exception(self, app, mock_client):
        mock_client.get_futures_quote.side_effect = Exception("fail")
        r = app.get("/api/v1/easyxt/futures/quote", params={"symbols": "IF2506"})
        assert r.status_code == 200
        assert r.json()["error"] == "获取失败"

    def test_get_futures_kline(self, app):
        r = app.get("/api/v1/easyxt/futures/kline", params={"symbol": "IF2506"})
        assert r.status_code == 200
        assert r.json()["count"] == 1

    def test_get_futures_kline_with_params(self, app):
        r = app.get(
            "/api/v1/easyxt/futures/kline",
            params={
                "symbol": "IF2506",
                "period": "5m",
                "count": 50,
                "start_date": "2025-01-01",
                "end_date": "2025-06-01",
            },
        )
        assert r.status_code == 200

    def test_get_futures_kline_exception(self, app, mock_client):
        mock_client.get_futures_kline.side_effect = Exception("fail")
        r = app.get("/api/v1/easyxt/futures/kline", params={"symbol": "IF2506"})
        assert r.status_code == 200
        assert r.json()["data"] == []

    def test_get_futures_positions(self, app):
        r = app.get("/api/v1/easyxt/futures/positions")
        assert r.status_code == 200
        assert r.json()["count"] == 1

    def test_get_futures_positions_not_connected(self, app, mock_client):
        mock_client._trade.is_connected = False
        r = app.get("/api/v1/easyxt/futures/positions")
        assert r.status_code == 200
        assert r.json()["error"] == "QMT未连接"

    def test_place_futures_order_success(self, app):
        r = app.post("/api/v1/easyxt/futures/order", json={"symbol": "IF2506", "volume": 1})
        assert r.status_code == 200
        assert r.json()["data"]["order_id"] == "F_ORDER_1"

    def test_place_futures_order_not_connected(self, app, mock_client):
        mock_client._trade.is_connected = False
        r = app.post("/api/v1/easyxt/futures/order", json={"symbol": "IF2506", "volume": 1})
        assert r.status_code == 400

    def test_place_futures_order_exception(self, app, mock_client):
        mock_client.buy_futures.side_effect = Exception("fail")
        r = app.post("/api/v1/easyxt/futures/order", json={"symbol": "IF2506", "volume": 1})
        assert r.status_code == 200
        assert r.json()["error"] == "下单失败"

    def test_cancel_futures_order_success(self, app):
        r = app.post("/api/v1/easyxt/futures/cancel/123")
        assert r.status_code == 200
        assert r.json()["data"]["success"] is True

    def test_cancel_futures_order_not_connected(self, app, mock_client):
        mock_client._trade.is_connected = False
        r = app.post("/api/v1/easyxt/futures/cancel/123")
        assert r.status_code == 400

    def test_cancel_futures_order_exception(self, app, mock_client):
        mock_client.cancel_futures_order.side_effect = Exception("fail")
        r = app.post("/api/v1/easyxt/futures/cancel/123")
        assert r.status_code == 200
        assert r.json()["error"] == "撤单失败"

    # ── 期权 ──────────────────────────────────────────────────────────────

    def test_get_option_underlyings(self, app):
        r = app.get("/api/v1/easyxt/options/underlyings")
        assert r.status_code == 200
        assert r.json()["count"] == 1

    def test_get_option_underlyings_exception(self, app, mock_client):
        mock_client.get_option_underlying_list.side_effect = Exception("fail")
        r = app.get("/api/v1/easyxt/options/underlyings")
        assert r.status_code == 200
        assert r.json()["data"] == []

    def test_get_option_list(self, app):
        r = app.get("/api/v1/easyxt/options/list")
        assert r.status_code == 200
        assert r.json()["count"] == 1

    def test_get_option_list_with_params(self, app):
        r = app.get(
            "/api/v1/easyxt/options/list", params={"underlying": "510300.XSHG", "dedate": "202506", "opt_type": "CALL"}
        )
        assert r.status_code == 200

    def test_get_option_list_exception(self, app, mock_client):
        mock_client.get_option_list.side_effect = Exception("fail")
        r = app.get("/api/v1/easyxt/options/list")
        assert r.status_code == 200
        assert r.json()["data"] == []

    def test_get_options_quote(self, app):
        r = app.get("/api/v1/easyxt/options/quote", params={"symbols": "10003251,10003252"})
        assert r.status_code == 200

    def test_get_options_quote_exception(self, app, mock_client):
        mock_client.get_option_quote.side_effect = Exception("fail")
        r = app.get("/api/v1/easyxt/options/quote", params={"symbols": "10003251"})
        assert r.status_code == 200
        assert r.json()["error"] == "获取失败"

    def test_get_option_kline(self, app):
        r = app.get("/api/v1/easyxt/options/kline", params={"symbol": "10003251"})
        assert r.status_code == 200
        assert r.json()["count"] == 1

    def test_get_option_kline_exception(self, app, mock_client):
        mock_client.get_option_kline.side_effect = Exception("fail")
        r = app.get("/api/v1/easyxt/options/kline", params={"symbol": "10003251"})
        assert r.status_code == 200
        assert r.json()["data"] == []

    def test_get_option_positions(self, app):
        r = app.get("/api/v1/easyxt/options/positions")
        assert r.status_code == 200
        assert r.json()["count"] == 1

    def test_get_option_positions_not_connected(self, app, mock_client):
        mock_client._trade.is_connected = False
        r = app.get("/api/v1/easyxt/options/positions")
        assert r.status_code == 200
        assert r.json()["error"] == "QMT未连接"

    def test_place_option_order_success(self, app):
        r = app.post("/api/v1/easyxt/options/order", json={"symbol": "10003251", "volume": 10})
        assert r.status_code == 200
        assert r.json()["data"]["order_id"] == "OPT_ORDER_1"

    def test_place_option_order_not_connected(self, app, mock_client):
        mock_client._trade.is_connected = False
        r = app.post("/api/v1/easyxt/options/order", json={"symbol": "10003251", "volume": 10})
        assert r.status_code == 400

    def test_place_option_order_exception(self, app, mock_client):
        mock_client.buy_option.side_effect = Exception("fail")
        r = app.post("/api/v1/easyxt/options/order", json={"symbol": "10003251", "volume": 10})
        assert r.status_code == 200
        assert r.json()["error"] == "下单失败"

    def test_cancel_option_order_success(self, app):
        r = app.post("/api/v1/easyxt/options/cancel/456")
        assert r.status_code == 200
        assert r.json()["data"]["success"] is True

    def test_cancel_option_order_not_connected(self, app, mock_client):
        mock_client._trade.is_connected = False
        r = app.post("/api/v1/easyxt/options/cancel/456")
        assert r.status_code == 400

    def test_cancel_option_order_exception(self, app, mock_client):
        mock_client.cancel_option_order.side_effect = Exception("fail")
        r = app.post("/api/v1/easyxt/options/cancel/456")
        assert r.status_code == 200
        assert r.json()["error"] == "撤单失败"


# ══════════════════════════════════════════════════════════════════════════════
# 3. Market Router (8 endpoints)
# ══════════════════════════════════════════════════════════════════════════════


class TestMarketRouter:
    """测试 market.py 路由 - 状态、行情、K线、股票列表、QMT检测"""

    @pytest.fixture
    def app(self):
        from backend.src.apps.system.api.easyxt.market import router

        app = FastAPI()
        app.include_router(router, prefix="/api/v1/easyxt")
        return TestClient(app)

    @pytest.fixture(autouse=True)
    def mock_deps(self):
        mc = MagicMock()
        mc.status.return_value = {"available": True, "source": "akshare"}
        mc.get_quote.return_value = {"symbol": "000001.SZ", "price": 10.5}
        mc.get_quotes.return_value = [{"symbol": "000001.SZ", "price": 10.5}]
        mc.get_kline.return_value = [{"date": "2025-01-01", "close": 10.5}]
        mc.data.get_stock_list.return_value = [{"code": "000001.SZ"}]
        with (
            patch("backend.src.apps.system.api.easyxt.market.get_easyxt_client", return_value=mc),
            patch("backend.src.apps.system.api.easyxt.market._resolve_source", return_value=None),
            patch(
                "backend.src.apps.system.api.easyxt.market._detect_xtquant_runtime_info",
                return_value={
                    "xtquant_available": False,
                    "xtquant_path": None,
                    "data_dir": None,
                    "venv_python": "C:/ML/.venv/Scripts/python.exe",
                },
            ),
            patch(
                "backend.src.apps.system.api.easyxt.market._preferred_python_executable",
                return_value="C:/ML/.venv/Scripts/python.exe",
            ),
        ):
            yield mc

    def test_get_status_success(self, app):
        r = app.get("/api/v1/easyxt/status")
        assert r.status_code == 200
        assert r.json()["data"]["available"] is True

    def test_get_status_exception(self, app, mock_deps):
        mock_deps.status.side_effect = Exception("fail")
        r = app.get("/api/v1/easyxt/status")
        assert r.status_code == 200
        assert r.json()["data"]["available"] is False

    def test_get_runtime_info_success(self, app):
        r = app.get("/api/v1/easyxt/runtime")
        assert r.status_code == 200
        assert r.json()["data"]["easyxt"]["available"] is True

    def test_get_runtime_info_exception(self, app, mock_deps):
        mock_deps.status.side_effect = Exception("fail")
        r = app.get("/api/v1/easyxt/runtime")
        assert r.status_code == 200
        assert r.json()["data"]["easyxt"] is None

    def test_detect_qmt(self, app):
        r = app.get("/api/v1/easyxt/qmt/detect")
        assert r.status_code == 200
        data = r.json()["data"]
        assert "xtquant_installed" in data
        assert "qmt_paths" in data

    def test_get_quote(self, app):
        r = app.get("/api/v1/easyxt/market/quote", params={"symbol": "000001.SZ"})
        assert r.status_code == 200
        assert r.json()["data"]["price"] == 10.5

    def test_get_quote_exception(self, app, mock_deps):
        mock_deps.get_quote.side_effect = Exception("fail")
        r = app.get("/api/v1/easyxt/market/quote", params={"symbol": "000001.SZ"})
        assert r.status_code == 500

    def test_get_quotes(self, app):
        r = app.get("/api/v1/easyxt/market/quotes", params={"symbols": "000001.SZ,600000.SH"})
        assert r.status_code == 200
        assert len(r.json()["data"]) == 1

    def test_get_quotes_exception(self, app, mock_deps):
        mock_deps.get_quotes.side_effect = Exception("fail")
        r = app.get("/api/v1/easyxt/market/quotes", params={"symbols": "000001.SZ"})
        assert r.status_code == 500

    def test_get_kline(self, app):
        r = app.get("/api/v1/easyxt/market/kline", params={"symbol": "000001.SZ"})
        assert r.status_code == 200
        assert r.json()["count"] == 1

    def test_get_kline_with_params(self, app):
        r = app.get(
            "/api/v1/easyxt/market/kline",
            params={
                "symbol": "000001.SZ",
                "period": "5m",
                "count": 50,
                "start_date": "2025-01-01",
                "end_date": "2025-06-01",
            },
        )
        assert r.status_code == 200

    def test_get_kline_exception(self, app, mock_deps):
        mock_deps.get_kline.side_effect = Exception("fail")
        r = app.get("/api/v1/easyxt/market/kline", params={"symbol": "000001.SZ"})
        assert r.status_code == 500

    def test_get_stock_list(self, app):
        r = app.get("/api/v1/easyxt/market/stock-list")
        assert r.status_code == 200
        assert r.json()["count"] == 1

    def test_get_stock_list_empty(self, app, mock_deps):
        mock_deps.data.get_stock_list.return_value = []
        r = app.get("/api/v1/easyxt/market/stock-list")
        assert r.status_code == 200
        assert r.json()["message"] == "股票列表为空"

    def test_get_stock_list_alias(self, app):
        r = app.get("/api/v1/easyxt/market/stocks")
        assert r.status_code == 200
        assert r.json()["count"] == 1

    def test_get_stock_list_exception(self, app, mock_deps):
        mock_deps.data.get_stock_list.side_effect = Exception("fail")
        r = app.get("/api/v1/easyxt/market/stock-list")
        assert r.status_code == 200
        assert r.json()["data"] == []


# ══════════════════════════════════════════════════════════════════════════════
# 4. Analysis Router (3 endpoints)
# ══════════════════════════════════════════════════════════════════════════════


class TestAnalysisRouter:
    """测试 analysis.py 路由 - 风险分析、因子计算"""

    @pytest.fixture
    def app(self):
        from backend.src.apps.system.api.easyxt.analysis import router

        app = FastAPI()
        app.include_router(router, prefix="/api/v1/easyxt")
        return TestClient(app)

    def test_risk_analysis_success(self, app):
        mock_analyzer = MagicMock()
        mock_analyzer.analyze.return_value = {"var": 5000, "max_loss": 10000}
        with (
            patch("backend.src.apps.system.api.easyxt.analysis._resolve_source", return_value=None),
            patch(
                "backend.src.apps.market_data.infrastructure.easyxt.core.risk_analysis.get_analyzer",
                return_value=mock_analyzer,
            ),
        ):
            r = app.post(
                "/api/v1/easyxt/risk/analysis",
                json={"symbol": "000001.SZ", "position": 1000, "cost": 10.0, "confidence": 0.95, "days": 60},
            )
        assert r.status_code == 200
        assert r.json()["data"]["var"] == 5000

    def test_risk_analysis_exception(self, app):
        with (
            patch("backend.src.apps.system.api.easyxt.analysis._resolve_source", return_value=None),
            patch(
                "backend.src.apps.market_data.infrastructure.easyxt.core.risk_analysis.get_analyzer",
                side_effect=Exception("fail"),
            ),
        ):
            r = app.post("/api/v1/easyxt/risk/analysis", json={"symbol": "000001.SZ", "position": 1000, "cost": 10.0})
        assert r.status_code == 200
        assert r.json()["data"] is None

    def test_factor_compute_success(self, app):
        mock_api = MagicMock()
        bars = [
            {"date": f"2025-{i:02d}-01", "open": 10, "high": 11, "low": 9, "close": 10.5, "volume": 1000}
            for i in range(1, 32)
        ]
        mock_api.get_kline.return_value = bars
        with (
            patch("backend.src.apps.system.api.easyxt.analysis._resolve_source", return_value=None),
            patch("backend.src.apps.market_data.infrastructure.easyxt.core.DataAPI", return_value=mock_api),
            patch(
                "backend.src.apps.backtest.infrastructure.alphalens_engine.compute_builtin_factor",
                return_value=__import__("pandas").Series([0.1] * 31),
            ),
        ):
            r = app.post(
                "/api/v1/easyxt/factor/compute",
                json={"symbol": "000001.SZ", "period": "1d", "count": 30, "forward_days": 5, "factor_name": "alpha001"},
            )
        assert r.status_code == 200
        assert r.json()["data"]["symbol"] == "000001.SZ"

    def test_factor_compute_empty_bars(self, app):
        mock_api = MagicMock()
        mock_api.get_kline.return_value = []
        with (
            patch("backend.src.apps.system.api.easyxt.analysis._resolve_source", return_value=None),
            patch("backend.src.apps.market_data.infrastructure.easyxt.core.DataAPI", return_value=mock_api),
        ):
            r = app.post("/api/v1/easyxt/factor/compute", json={"symbol": "000001.SZ", "period": "1d", "count": 30})
        assert r.status_code == 200
        assert r.json()["data"] is None

    def test_factor_compute_exception(self, app):
        with (
            patch("backend.src.apps.system.api.easyxt.analysis._resolve_source", return_value=None),
            patch("backend.src.apps.market_data.infrastructure.easyxt.core.DataAPI", side_effect=Exception("fail")),
        ):
            r = app.post("/api/v1/easyxt/factor/compute", json={"symbol": "000001.SZ", "period": "1d", "count": 30})
        assert r.status_code == 200
        assert r.json()["data"] is None

    def test_list_factors(self, app):
        r = app.get("/api/v1/easyxt/factor/list")
        assert r.status_code == 200
        factors = r.json()["data"]
        assert len(factors) == 10
        assert factors[0]["value"] == "alpha001"


# ══════════════════════════════════════════════════════════════════════════════
# 5. Financial Router (4 endpoints)
# ══════════════════════════════════════════════════════════════════════════════


class TestFinancialRouter:
    """测试 financial.py 路由 - 财务数据、交易日历、批量下载、因子计算"""

    @pytest.fixture
    def app(self):
        from backend.src.apps.system.api.easyxt.financial import router

        app = FastAPI()
        app.include_router(router, prefix="/api/v1/easyxt")
        return TestClient(app)

    @pytest.fixture(autouse=True)
    def mock_client(self):
        mc = MagicMock()
        mc.get_financial_data.return_value = {"000001.SZ": {"revenue": 100000}}
        mc.get_trading_dates.return_value = ["2025-01-01", "2025-01-02"]
        mc.download_history_batch.return_value = {"success": True, "count": 2}
        with patch("backend.src.apps.system.api.easyxt.financial.get_easyxt_client", return_value=mc):
            yield mc

    def test_get_financial_data(self, app, mock_client):
        r = app.post(
            "/api/v1/easyxt/market/financial",
            json={"codes": ["000001.SZ"], "tables": ["balance_sheet"], "start": "2024-01-01", "end": "2024-12-31"},
        )
        assert r.status_code == 200
        assert "000001.SZ" in r.json()["data"]

    def test_get_financial_data_exception(self, app, mock_client):
        mock_client.get_financial_data.side_effect = Exception("fail")
        r = app.post("/api/v1/easyxt/market/financial", json={"codes": ["000001.SZ"]})
        assert r.status_code == 500

    def test_get_trading_dates(self, app):
        r = app.get("/api/v1/easyxt/market/trading-dates")
        assert r.status_code == 200
        assert len(r.json()["data"]) == 2

    def test_get_trading_dates_with_params(self, app):
        r = app.get(
            "/api/v1/easyxt/market/trading-dates",
            params={"market": "SZ", "start": "2025-01-01", "end": "2025-06-01", "count": 100},
        )
        assert r.status_code == 200

    def test_get_trading_dates_exception(self, app, mock_client):
        mock_client.get_trading_dates.side_effect = Exception("fail")
        r = app.get("/api/v1/easyxt/market/trading-dates")
        assert r.status_code == 500

    def test_download_history_data(self, app):
        r = app.post(
            "/api/v1/easyxt/market/download",
            json={"codes": ["000001.SZ"], "period": "1d", "start": "2024-01-01", "end": "2024-12-31"},
        )
        assert r.status_code == 200
        assert r.json()["data"]["success"] is True

    def test_download_history_data_exception(self, app, mock_client):
        mock_client.download_history_batch.side_effect = Exception("fail")
        r = app.post("/api/v1/easyxt/market/download", json={"codes": ["000001.SZ"]})
        assert r.status_code == 500

    def test_compute_easy_factor(self, app):
        mock_adapter = MagicMock()
        mock_adapter.compute_easy_factor.return_value = {"000001.SZ": {"alpha001": 0.5}}
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.easy_xt_adapter.get_adapter",
            return_value=mock_adapter,
        ):
            r = app.post(
                "/api/v1/easyxt/factor/easy-factor",
                json={
                    "codes": ["000001.SZ"],
                    "factors": ["alpha001"],
                    "start_date": "2024-01-01",
                    "end_date": "2024-12-31",
                },
            )
        assert r.status_code == 200
        assert "000001.SZ" in r.json()["data"]

    def test_compute_easy_factor_exception(self, app):
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.easy_xt_adapter.get_adapter",
            side_effect=Exception("fail"),
        ):
            r = app.post("/api/v1/easyxt/factor/easy-factor", json={"codes": ["000001.SZ"], "factors": ["alpha001"]})
        assert r.status_code == 500


# ══════════════════════════════════════════════════════════════════════════════
# 6. Paper Trading Router (5 endpoints)
# ══════════════════════════════════════════════════════════════════════════════


class TestPaperTradingRouter:
    """测试 paper.py 路由 - 模拟交易（兼容层）"""

    @pytest.fixture
    def app(self):
        from backend.src.apps.system.api.easyxt.paper import router

        app = FastAPI()
        app.include_router(router, prefix="/api/v1/easyxt")
        return TestClient(app)

    @pytest.fixture
    def mock_engine(self):
        me = MagicMock()
        me.get_status.return_value = {"is_running": True, "cash": 500000}
        me.place_order.return_value = {"success": True, "order_id": "P1"}
        return me

    def test_get_paper_trading_status(self, app, mock_engine):
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.paper_trading.get_engine", return_value=mock_engine
        ):
            r = app.get("/api/v1/easyxt/paper-trading/status")
        assert r.status_code == 200
        assert r.json()["data"]["is_running"] is True

    def test_get_paper_trading_status_exception(self, app):
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.paper_trading.get_engine",
            side_effect=Exception("fail"),
        ):
            r = app.get("/api/v1/easyxt/paper-trading/status")
        assert r.status_code == 200
        assert r.json()["data"] is None

    def test_place_paper_order_success(self, app, mock_engine):
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.paper_trading.get_engine", return_value=mock_engine
        ):
            r = app.post(
                "/api/v1/easyxt/paper-trading/order",
                json={"symbol": "000001.SZ", "side": "buy", "volume": 100, "price": 10.5},
            )
        assert r.status_code == 200
        assert r.json()["data"]["order_id"] == "P1"

    def test_place_paper_order_failure(self, app, mock_engine):
        mock_engine.place_order.return_value = {"success": False}
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.paper_trading.get_engine", return_value=mock_engine
        ):
            r = app.post(
                "/api/v1/easyxt/paper-trading/order", json={"symbol": "000001.SZ", "side": "buy", "volume": 100}
            )
        assert r.status_code == 200
        assert r.json()["message"] == "下单失败"

    def test_place_paper_order_exception(self, app):
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.paper_trading.get_engine",
            side_effect=Exception("fail"),
        ):
            r = app.post(
                "/api/v1/easyxt/paper-trading/order", json={"symbol": "000001.SZ", "side": "buy", "volume": 100}
            )
        assert r.status_code == 200
        assert r.json()["data"] is None

    def test_start_paper_trading(self, app, mock_engine):
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.paper_trading.get_engine", return_value=mock_engine
        ):
            r = app.post("/api/v1/easyxt/paper-trading/start")
        assert r.status_code == 200
        assert r.json()["data"]["is_running"] is True

    def test_start_paper_trading_exception(self, app):
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.paper_trading.get_engine",
            side_effect=Exception("fail"),
        ):
            r = app.post("/api/v1/easyxt/paper-trading/start")
        assert r.status_code == 200
        assert r.json()["data"] is None

    def test_stop_paper_trading(self, app, mock_engine):
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.paper_trading.get_engine", return_value=mock_engine
        ):
            r = app.post("/api/v1/easyxt/paper-trading/stop")
        assert r.status_code == 200
        assert r.json()["data"]["is_running"] is False

    def test_stop_paper_trading_exception(self, app):
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.paper_trading.get_engine",
            side_effect=Exception("fail"),
        ):
            r = app.post("/api/v1/easyxt/paper-trading/stop")
        assert r.status_code == 200
        assert r.json()["data"] is None

    def test_reset_paper_trading(self, app, mock_engine):
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.paper_trading.get_engine", return_value=mock_engine
        ):
            r = app.post("/api/v1/easyxt/paper-trading/reset")
        assert r.status_code == 200
        assert r.json()["data"]["is_running"] is False

    def test_reset_paper_trading_exception(self, app):
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.paper_trading.get_engine",
            side_effect=Exception("fail"),
        ):
            r = app.post("/api/v1/easyxt/paper-trading/reset")
        assert r.status_code == 200
        assert r.json()["data"] is None
