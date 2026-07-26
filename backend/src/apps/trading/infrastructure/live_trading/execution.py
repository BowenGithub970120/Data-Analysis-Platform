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
    if float(base_qty or 0.0) <= 0:
        return 0.0
    if not hasattr(client, "get_ticker"):
        return float(base_qty or 0.0)
    try:
        ticker = client.get_ticker(symbol=symbol)
    except Exception as _exc:
        logger.exception("Suppressed error in execution")
        return float(base_qty or 0.0)
    if not isinstance(ticker, dict):
        return float(base_qty or 0.0)
    try:
        price = float(
            ticker.get("last") or ticker.get("lastPr") or ticker.get("lastPrice") or ticker.get("price") or 0.0
        )
    except Exception as _exc:
        logger.exception("Suppressed error in execution")
        price = 0.0
    if price <= 0:
        return float(base_qty or 0.0)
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
