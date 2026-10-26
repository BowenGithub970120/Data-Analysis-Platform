"""Gateway(QMT) 下单守门测试（ADR-056 决策 7）。

背景：gateway 走 ``TradeAPI._place_order`` → ``xtquant.order_stock``（真实券商委托），
历史实现**没有任何限额校验**——风控参数只定义在 ``AdvancedTradeAPI`` 里，
而 gateway 实际调用的是 ``TradeAPI``，两者互不相干，于是"配了风控也拦不住单"。

本文件验证两件事：
1. 领域判定 ``guard_gateway_order`` 的 fail-closed 语义；
2. ``GatewayManager.submit_order`` 真的在调用下单前执行了判定（拦截时不触达 easyxt）。
"""

from __future__ import annotations

import time
from types import SimpleNamespace
from typing import Any

import pytest

from backend.src.apps.trading.domain.order_guard import guard_gateway_order
from backend.src.bootstrap.gateway_manager import GatewayManager, GatewaySession

# ── 1. 领域判定 ──────────────────────────────────────────────────────────────


class TestGuardGatewayOrder:
    def test_allows_within_limits(self):
        decision = guard_gateway_order(
            order_value=1000.0,
            max_single_order_value=100000,
            max_daily_order_value=1000000,
            today_order_value=0.0,
        )
        assert decision.allowed
        assert decision.code == ""

    def test_rejects_unknown_order_value(self):
        """取不到价格 → 无法确定金额 → 拒绝（fail-closed）。"""
        decision = guard_gateway_order(
            order_value=None,
            max_single_order_value=100000,
            max_daily_order_value=1000000,
        )
        assert not decision.allowed
        assert decision.code == "order_value_unknown"

    def test_rejects_non_positive_order_value(self):
        decision = guard_gateway_order(
            order_value=0.0,
            max_single_order_value=100000,
            max_daily_order_value=1000000,
        )
        assert not decision.allowed
        assert decision.code == "invalid_order_value"

    def test_rejects_when_single_limit_missing(self):
        decision = guard_gateway_order(
            order_value=1000.0,
            max_single_order_value=None,
            max_daily_order_value=1000000,
        )
        assert not decision.allowed
        assert decision.code == "limit_not_configured"

    def test_rejects_when_daily_limit_missing(self):
        decision = guard_gateway_order(
            order_value=1000.0,
            max_single_order_value=100000,
            max_daily_order_value=0,
        )
        assert not decision.allowed
        assert decision.code == "limit_not_configured"

    def test_rejects_over_single_limit(self):
        decision = guard_gateway_order(
            order_value=200000.0,
            max_single_order_value=100000,
            max_daily_order_value=1000000,
        )
        assert not decision.allowed
        assert decision.code == "exceeds_max_single_order_value"

    def test_rejects_over_daily_limit(self):
        decision = guard_gateway_order(
            order_value=1000.0,
            max_single_order_value=100000,
            max_daily_order_value=1000000,
            today_order_value=999500.0,
        )
        assert not decision.allowed
        assert decision.code == "exceeds_max_daily_order_value"


# ── 2. GatewayManager 层：拦截时不得触达下单 ────────────────────────────────


class FakeEasyXT:
    def __init__(self, risk_params: dict[str, Any], quote: dict[str, Any]):
        self._risk_params = risk_params
        self._quote = quote
        self.trade = SimpleNamespace(is_connected=True)
        self.data = SimpleNamespace(get_realtime_quote=lambda symbol: self._quote)
        self.buy_calls: list[dict[str, Any]] = []
        self.sell_calls: list[dict[str, Any]] = []

    def get_risk_params(self) -> dict[str, Any]:
        return self._risk_params

    def buy(self, *, symbol: str, volume: int, price: float = 0.0, order_type: str = "MARKET") -> int:
        self.buy_calls.append({"symbol": symbol, "volume": volume, "price": price})
        return 1001

    def sell(self, *, symbol: str, volume: int, price: float = 0.0, order_type: str = "MARKET") -> int:
        self.sell_calls.append({"symbol": symbol, "volume": volume, "price": price})
        return 2002


def _make_session(easyxt: FakeEasyXT) -> GatewaySession:
    return GatewaySession(
        gateway_key="gw-test",
        exchange="qmt",
        account_id="acc-1",
        easyxt=easyxt,  # type: ignore[arg-type]
        status="running",
    )


@pytest.fixture
def patched_session(monkeypatch: pytest.MonkeyPatch):
    """把 GatewayManager._require_connected_session 换成可控会话。"""

    def _install(easyxt: FakeEasyXT) -> GatewaySession:
        session = _make_session(easyxt)
        monkeypatch.setattr(
            GatewayManager,
            "_require_connected_session",
            classmethod(lambda cls, gateway_key: session),
        )
        return session

    return _install


class TestGatewayManagerSubmitOrder:
    def test_limit_order_within_limit_is_placed(self, patched_session):
        easyxt = FakeEasyXT({"max_single_order_value": 100000, "max_daily_order_value": 1000000}, {})
        session = patched_session(easyxt)

        result = GatewayManager.submit_order("gw-test", "000001.SZ", 100, "buy", price=10.0)

        assert result["success"] is True
        assert result["order_id"] == 1001
        assert len(easyxt.buy_calls) == 1
        assert session.daily_order_value == pytest.approx(1000.0)

    def test_market_order_uses_realtime_price(self, patched_session):
        easyxt = FakeEasyXT(
            {"max_single_order_value": 100000, "max_daily_order_value": 1000000},
            {"price": 12.5},
        )
        session = patched_session(easyxt)

        result = GatewayManager.submit_order("gw-test", "000001.SZ", 100, "buy", price=0.0)

        assert result["success"] is True
        assert result["order_value"] == pytest.approx(1250.0)
        assert session.daily_order_value == pytest.approx(1250.0)

    def test_market_order_without_price_is_rejected(self, patched_session):
        """取不到实时价 → 无法确定金额 → 拒绝，且不触达 easyxt 下单。"""
        easyxt = FakeEasyXT(
            {"max_single_order_value": 100000, "max_daily_order_value": 1000000},
            {},
        )
        patched_session(easyxt)

        with pytest.raises(ValueError, match="order_value_unknown"):
            GatewayManager.submit_order("gw-test", "000001.SZ", 100, "buy", price=0.0)

        assert easyxt.buy_calls == []

    def test_over_single_limit_is_rejected_before_order(self, patched_session):
        easyxt = FakeEasyXT(
            {"max_single_order_value": 1000, "max_daily_order_value": 1000000},
            {},
        )
        patched_session(easyxt)

        with pytest.raises(ValueError, match="exceeds_max_single_order_value"):
            GatewayManager.submit_order("gw-test", "000001.SZ", 1000, "buy", price=10.0)

        assert easyxt.buy_calls == []

    def test_over_daily_limit_is_rejected(self, patched_session):
        easyxt = FakeEasyXT(
            {"max_single_order_value": 100000, "max_daily_order_value": 5000},
            {},
        )
        session = patched_session(easyxt)
        # 模拟"当日已累计"：日期必须与今天一致，否则会触发跨日归零
        session.daily_order_value = 4500.0
        session.daily_order_date = time.strftime("%Y-%m-%d")

        with pytest.raises(ValueError, match="exceeds_max_daily_order_value"):
            GatewayManager.submit_order("gw-test", "000001.SZ", 1000, "buy", price=1.0)

        assert easyxt.buy_calls == []

    def test_missing_risk_params_is_rejected(self, patched_session):
        """风控参数读不到 → 按未配置处理 → 拒绝（fail-closed）。"""
        easyxt = FakeEasyXT({}, {})
        patched_session(easyxt)

        with pytest.raises(ValueError, match="limit_not_configured"):
            GatewayManager.submit_order("gw-test", "000001.SZ", 100, "buy", price=10.0)

        assert easyxt.buy_calls == []

    def test_daily_counter_resets_next_day(self, patched_session):
        easyxt = FakeEasyXT(
            {"max_single_order_value": 100000, "max_daily_order_value": 1000000},
            {},
        )
        session = patched_session(easyxt)
        session.daily_order_value = 999999.0
        session.daily_order_date = "1999-01-01"

        result = GatewayManager.submit_order("gw-test", "000001.SZ", 100, "buy", price=10.0)

        assert result["success"] is True
        assert session.daily_order_value == pytest.approx(1000.0)
