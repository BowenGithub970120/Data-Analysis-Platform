"""live_trading 执行层单测（mock HTTP，零外网）。

ADR-056 要求给 live_trading（4,679 行，此前零测试）补 mock-HTTP 单测，
重点锁两件事：

1. **报价失败必须 fail-closed**（决策 6）：现货买入取不到价格就拒绝下单，
   绝不能"用 base 数量当 quote 数量下单"——历史行为让买 1 BTC 的订单
   按 1 USDT 的量成交，是真实的资金损失路径。
2. **交易所错误不得被吞掉**：HTTP >= 400 或业务 code 非 00000 必须抛
   LiveTradingError，不能让上层以为下单成功。

本文件不发起真实网络请求：``requests.request`` 被替换为记录器。
"""

from __future__ import annotations

import json
from typing import Any

import pytest

from backend.src.apps.trading.infrastructure.live_trading import base as lt_base
from backend.src.apps.trading.infrastructure.live_trading.base import LiveTradingError
from backend.src.apps.trading.infrastructure.live_trading.bitget_spot import BitgetSpotClient
from backend.src.apps.trading.infrastructure.live_trading.execution import (
    _normalize_symbol_for_order,
    _quote_amount_from_base_qty,
    _signal_to_sides,
    place_order_from_signal,
)

# ── mock HTTP 基础设施 ───────────────────────────────────────────────────────


class FakeResponse:
    def __init__(self, status_code: int = 200, payload: Any = None, text: str | None = None):
        self.status_code = int(status_code)
        self._payload = payload if payload is not None else {}
        self.text = text if text is not None else json.dumps(self._payload)

    def json(self) -> Any:
        return self._payload


class HttpRecorder:
    """替换 requests.request，记录所有出站调用。"""

    def __init__(self, responses: list[FakeResponse] | None = None):
        self.calls: list[dict[str, Any]] = []
        self._responses = list(responses or [])

    def __call__(self, *, method: str, url: str, **kwargs: Any) -> FakeResponse:
        self.calls.append({"method": method, "url": url, **kwargs})
        if self._responses:
            return self._responses.pop(0)
        return FakeResponse(200, {"code": "00000", "data": {}})

    def paths(self) -> list[str]:
        return [c["url"] for c in self.calls]

    def order_calls(self) -> list[dict[str, Any]]:
        return [c for c in self.calls if "place-order" in c["url"]]


@pytest.fixture
def recorder(monkeypatch: pytest.MonkeyPatch) -> HttpRecorder:
    rec = HttpRecorder()
    monkeypatch.setattr(lt_base.requests, "request", rec)
    return rec


def _make_spot_client(**overrides: Any) -> BitgetSpotClient:
    kwargs: dict[str, Any] = {
        "api_key": "k",
        "secret_key": "s",
        "passphrase": "p",
        "base_url": "https://api.bitget.test",
    }
    kwargs.update(overrides)
    return BitgetSpotClient(**kwargs)


# ── 1. 报价换算：fail-closed ─────────────────────────────────────────────────


class TestQuoteAmountFailClosed:
    """ADR-056 决策 6 的核心回归锁。"""

    def test_converts_base_qty_with_price(self):
        class _Client:
            def get_ticker(self, *, symbol: str) -> dict[str, Any]:
                return {"last": "100"}

        assert _quote_amount_from_base_qty(_Client(), symbol="BTC/USDT", base_qty=2.0) == 200.0

    def test_rejects_when_ticker_raises(self):
        class _Client:
            def get_ticker(self, *, symbol: str) -> dict[str, Any]:
                raise RuntimeError("connection reset")

        with pytest.raises(LiveTradingError):
            _quote_amount_from_base_qty(_Client(), symbol="BTC/USDT", base_qty=2.0)

    def test_rejects_when_ticker_not_dict(self):
        class _Client:
            def get_ticker(self, *, symbol: str) -> Any:
                return ["not", "a", "dict"]

        with pytest.raises(LiveTradingError):
            _quote_amount_from_base_qty(_Client(), symbol="BTC/USDT", base_qty=2.0)

    def test_rejects_when_price_is_zero(self):
        class _Client:
            def get_ticker(self, *, symbol: str) -> dict[str, Any]:
                return {"last": "0"}

        with pytest.raises(LiveTradingError):
            _quote_amount_from_base_qty(_Client(), symbol="BTC/USDT", base_qty=2.0)

    def test_rejects_non_positive_base_qty(self):
        class _Client:
            def get_ticker(self, *, symbol: str) -> dict[str, Any]:
                return {"last": "100"}

        with pytest.raises(LiveTradingError):
            _quote_amount_from_base_qty(_Client(), symbol="BTC/USDT", base_qty=0.0)

    def test_rejects_when_client_cannot_price(self):
        class _Client:
            pass

        with pytest.raises(LiveTradingError):
            _quote_amount_from_base_qty(_Client(), symbol="BTC/USDT", base_qty=2.0)


# ── 2. 信号 → 方向映射 ───────────────────────────────────────────────────────


class TestSignalToSides:
    @pytest.mark.parametrize(
        ("signal", "expected"),
        [
            ("open_long", ("buy", "long", False)),
            ("add_long", ("buy", "long", False)),
            ("open_short", ("sell", "short", False)),
            ("add_short", ("sell", "short", False)),
            ("close_long", ("sell", "long", True)),
            ("reduce_long", ("sell", "long", True)),
            ("close_short", ("buy", "short", True)),
            ("reduce_short", ("buy", "short", True)),
        ],
    )
    def test_mapping(self, signal: str, expected: tuple[str, str, bool]):
        assert _signal_to_sides(signal) == expected

    def test_unsupported_signal_raises(self):
        with pytest.raises(LiveTradingError):
            _signal_to_sides("hodl")

    def test_spot_rejects_short(self):
        client = _make_spot_client()
        with pytest.raises(LiveTradingError):
            place_order_from_signal(
                client,
                signal_type="open_short",
                symbol="BTCUSDT",
                amount=1.0,
                market_type="spot",
            )


# ── 3. symbol 归一化 ─────────────────────────────────────────────────────────


class TestNormalizeSymbol:
    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("BTCUSDT", "BTC/USDT"),
            ("btcusdt", "BTC/USDT"),
            ("BTC/USDT", "BTC/USDT"),
            ("BTC/USDT:USDT", "BTC/USDT"),
            ("ETHUSD", "ETH/USD"),
        ],
    )
    def test_normalize(self, raw: str, expected: str):
        assert _normalize_symbol_for_order(raw) == expected

    def test_empty_symbol_passthrough(self):
        assert _normalize_symbol_for_order("") == ""


# ── 4. Bitget 现货下单的 HTTP 契约（mock HTTP）───────────────────────────────


class TestBitgetSpotMockHttp:
    def test_buy_sends_market_order_body(self, recorder: HttpRecorder):
        client = _make_spot_client()
        result = client.place_market_order(symbol="BTC/USDT", side="buy", size=200.0)

        order_calls = recorder.order_calls()
        assert len(order_calls) == 1
        call = order_calls[0]
        assert call["method"] == "POST"
        assert call["url"].endswith("/api/v2/spot/trade/place-order")
        body = json.loads(call["data"])
        assert body["side"] == "buy"
        assert body["symbol"] == "BTCUSDT"
        assert body["size"] == "200.0"
        assert body["orderType"] == "market"
        assert result.exchange_id == "bitget"

    def test_http_error_raises(self, monkeypatch: pytest.MonkeyPatch):
        rec = HttpRecorder([FakeResponse(400, {"code": "40001", "msg": "bad param"})])
        monkeypatch.setattr(lt_base.requests, "request", rec)
        client = _make_spot_client()
        with pytest.raises(LiveTradingError):
            client.place_market_order(symbol="BTC/USDT", side="buy", size=200.0)

    def test_business_code_error_raises(self, monkeypatch: pytest.MonkeyPatch):
        rec = HttpRecorder([FakeResponse(200, {"code": "40034", "msg": "insufficient balance"})])
        monkeypatch.setattr(lt_base.requests, "request", rec)
        client = _make_spot_client()
        with pytest.raises(LiveTradingError):
            client.place_market_order(symbol="BTC/USDT", side="buy", size=200.0)


# ── 5. 端到端 fail-closed：取价失败 ⇒ 一律不下单 ─────────────────────────────


class TestPlaceOrderFromSignalFailClosed:
    """最关键的一条：取价失败时**不得发出下单请求**。"""

    def test_ticker_failure_blocks_order(self, monkeypatch: pytest.MonkeyPatch):
        rec = HttpRecorder(
            [
                FakeResponse(500, {"code": "50000", "msg": "internal"}),
            ]
        )
        monkeypatch.setattr(lt_base.requests, "request", rec)
        client = _make_spot_client()

        with pytest.raises(LiveTradingError):
            place_order_from_signal(
                client,
                signal_type="open_long",
                symbol="BTCUSDT",
                amount=1.0,
                market_type="spot",
            )

        assert rec.order_calls() == [], "取价失败后仍发出了下单请求（资金风险路径）"

    def test_ticker_success_converts_to_quote_amount(self, monkeypatch: pytest.MonkeyPatch):
        rec = HttpRecorder(
            [
                FakeResponse(200, {"code": "00000", "data": [{"last": "50000"}]}),
                FakeResponse(200, {"code": "00000", "data": {"orderId": "998877"}}),
            ]
        )
        monkeypatch.setattr(lt_base.requests, "request", rec)
        client = _make_spot_client()

        result = place_order_from_signal(
            client,
            signal_type="open_long",
            symbol="BTCUSDT",
            amount=0.5,
            market_type="spot",
            client_order_id="cid-1",
        )

        order_calls = rec.order_calls()
        assert len(order_calls) == 1
        body = json.loads(order_calls[0]["data"])
        # 0.5 BTC × 50000 = 25000 USDT（quote 数量），不是 0.5
        assert float(body["size"]) == pytest.approx(25000.0)
        assert body["clientOid"] == "cid-1"
        assert result.exchange_order_id == "998877"

    def test_zero_amount_rejected_before_any_http(self, recorder: HttpRecorder):
        client = _make_spot_client()
        with pytest.raises(LiveTradingError):
            place_order_from_signal(
                client,
                signal_type="open_long",
                symbol="BTCUSDT",
                amount=0.0,
                market_type="spot",
            )
        assert recorder.calls == [], "非法数量不应触发任何出站请求"
