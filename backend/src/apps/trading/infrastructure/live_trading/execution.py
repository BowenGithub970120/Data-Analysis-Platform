"""
Translate a strategy signal into a direct-exchange order call.

Adapted from QuantDinger — import paths changed to backend.modules.live_trading.
Only core exchanges (Binance, Bitget) are directly imported.
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

from backend.src.apps.trading.infrastructure.live_trading.base import BaseRestClient, LiveOrderResult, LiveTradingError
from backend.src.apps.trading.infrastructure.live_trading.binance import BinanceFuturesClient
from backend.src.apps.trading.infrastructure.live_trading.binance_spot import BinanceSpotClient
from backend.src.apps.trading.infrastructure.live_trading.bitget import BitgetMixClient
from backend.src.apps.trading.infrastructure.live_trading.bitget_spot import BitgetSpotClient

# Lazy imports for optional exchange clients
OkxClient = None
BybitClient = None


def _normalize_symbol_for_order(symbol: str, market_type: str = "swap") -> str:
    if not symbol:
        return symbol
    sym = symbol.strip()
    if ":" in sym:
        sym = sym.split(":", 1)[0]
    sym = sym.upper()
    if "/" in sym:
        return sym
    common_quotes = ["USDT", "USD", "BTC", "ETH", "BUSD", "USDC"]
    for quote in common_quotes:
        if sym.endswith(quote) and len(sym) > len(quote):
            base = sym[: -len(quote)]
            if base:
                return f"{base}/{quote}"
    return f"{sym}/USDT"


def _signal_to_sides(signal_type: str) -> tuple[str, str, bool]:
    sig = (signal_type or "").strip().lower()
    if sig in ("open_long", "add_long"):
        return "buy", "long", False
    if sig in ("open_short", "add_short"):
        return "sell", "short", False
    if sig in ("close_long", "reduce_long"):
        return "sell", "long", True
    if sig in ("close_short", "reduce_short"):
        return "buy", "short", True
    raise LiveTradingError(f"Unsupported signal_type: {signal_type}")


def _quote_amount_from_base_qty(client: BaseRestClient, *, symbol: str, base_qty: float) -> float:
    """把 base 数量换算成 quote 数量（现货买入用）。

    ADR-056 决策 6（fail-closed）：取不到价格就**拒绝下单**。
    历史行为：报价失败时回退成"用 base 数量当 quote 数量下单"——现货买入量因此
    相差 base/quote 倍数（买 1 BTC 会按 1 USDT 的量下单），是真实的资金损失路径。
    """
    if float(base_qty or 0.0) <= 0:
        raise LiveTradingError("Invalid base quantity")
    if not hasattr(client, "get_ticker"):
        raise LiveTradingError(f"Client {type(client).__name__} 不支持取价，无法换算下单数量")
    try:
        ticker = client.get_ticker(symbol=symbol)
    except Exception as exc:
        logger.error("[execution] 取价失败（拒绝下单）: %s", exc, exc_info=True)
        raise LiveTradingError(f"取价失败，拒绝下单: {exc}") from exc
    if not isinstance(ticker, dict):
        raise LiveTradingError(f"取价返回格式异常，拒绝下单: {type(ticker).__name__}")
    try:
        price = float(
            ticker.get("last") or ticker.get("lastPr") or ticker.get("lastPrice") or ticker.get("price") or 0.0
        )
    except (TypeError, ValueError) as exc:
        logger.error("[execution] 价格解析失败（拒绝下单）: %s", exc)
        raise LiveTradingError(f"价格解析失败，拒绝下单: {exc}") from exc
    if price <= 0:
        raise LiveTradingError("取价结果为 0，拒绝下单")
    return float(base_qty or 0.0) * price


def place_order_from_signal(
    client: BaseRestClient,
    *,
    signal_type: str,
    symbol: str,
    amount: float,
    market_type: str = "swap",
    exchange_config: dict[str, Any] | None = None,
    client_order_id: str | None = None,
) -> LiveOrderResult:
    if amount is None:
        amount = 0.0
    qty = float(amount or 0.0)
    if qty <= 0:
        raise LiveTradingError("Invalid amount")

    side, pos_side, reduce_only = _signal_to_sides(signal_type)

    cfg = exchange_config if isinstance(exchange_config, dict) else {}
    mt = (market_type or cfg.get("market_type") or "swap").strip().lower()
    if mt in ("futures", "future", "perp", "perpetual"):
        mt = "swap"

    if mt == "spot" and ("short" in (signal_type or "").lower()):
        raise LiveTradingError("spot market does not support short signals")

    symbol = _normalize_symbol_for_order(symbol, market_type=mt)

    if isinstance(client, BinanceFuturesClient):
        return client.place_market_order(
            symbol=symbol,
            side="BUY" if side == "buy" else "SELL",
            quantity=qty,
            reduce_only=reduce_only,
            position_side=pos_side,
            client_order_id=client_order_id,
        )
    if isinstance(client, BitgetMixClient):
        margin_coin = str(cfg.get("margin_coin") or cfg.get("marginCoin") or "USDT")
        product_type = str(cfg.get("product_type") or cfg.get("productType") or "USDT-FUTURES")
        margin_mode = str(cfg.get("margin_mode") or cfg.get("marginMode") or cfg.get("td_mode") or "cross")
        return client.place_market_order(
            symbol=symbol,
            side=side,
            size=qty,
            margin_coin=margin_coin,
            product_type=product_type,
            margin_mode=margin_mode,
            reduce_only=reduce_only,
            client_order_id=client_order_id,
        )
    if isinstance(client, BinanceSpotClient):
        return client.place_market_order(
            symbol=symbol,
            side="BUY" if side == "buy" else "SELL",
            quantity=qty,
            client_order_id=client_order_id,
        )
    if isinstance(client, BitgetSpotClient):
        spot_size = qty
        if side == "buy":
            spot_size = _quote_amount_from_base_qty(client, symbol=symbol, base_qty=qty)
        return client.place_market_order(
            symbol=symbol,
            side=side,
            size=spot_size,
            client_order_id=client_order_id,
        )

    # OKX (lazy import)
    global OkxClient
    if OkxClient is None:
        try:
            from backend.src.apps.trading.infrastructure.live_trading.okx import OkxClient as _OkxClient

            OkxClient = _OkxClient
        except ImportError:
            pass
    if OkxClient is not None and isinstance(client, OkxClient):
        td_mode = cfg.get("margin_mode") or cfg.get("td_mode") or "cross"
        return client.place_market_order(
            symbol=symbol,
            side=side,
            pos_side=pos_side,
            size=qty,
            market_type=mt,
            td_mode=str(td_mode),
            reduce_only=reduce_only,
            client_order_id=client_order_id,
        )

    # Bybit (lazy import)
    global BybitClient
    if BybitClient is None:
        try:
            from backend.src.apps.trading.infrastructure.live_trading.bybit import BybitClient as _BybitClient

            BybitClient = _BybitClient
        except ImportError:
            pass
    if BybitClient is not None and isinstance(client, BybitClient):
        return client.place_market_order(
            symbol=symbol,
            side=side,
            qty=qty,
            reduce_only=reduce_only,
            pos_side=pos_side,
            client_order_id=client_order_id,
        )

    raise LiveTradingError(f"Unsupported client type: {type(client)}")
