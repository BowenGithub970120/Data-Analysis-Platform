"""
Factory for direct exchange clients.

Adapted from QuantDinger — import paths changed to backend.modules.live_trading.
Only core exchanges (Binance, Bitget) are imported directly; others lazy-imported.
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

from backend.src.apps.trading.infrastructure.live_trading.base import BaseRestClient, LiveTradingError
from backend.src.apps.trading.infrastructure.live_trading.binance import BinanceFuturesClient
from backend.src.apps.trading.infrastructure.live_trading.binance_spot import BinanceSpotClient
from backend.src.apps.trading.infrastructure.live_trading.bitget import BitgetMixClient
from backend.src.apps.trading.infrastructure.live_trading.bitget_spot import BitgetSpotClient

# Lazy imports for optional exchange clients
OkxClient = None
BybitClient = None
CoinbaseExchangeClient = None
KrakenClient = None
KrakenFuturesClient = None
KucoinSpotClient = None
KucoinFuturesClient = None
GateSpotClient = None
GateUsdtFuturesClient = None
DeepcoinClient = None
HtxClient = None
IBKRClient = None
MT5Client = None
AlpacaClient = None


def _get(cfg: dict[str, Any], *keys: str) -> str:
    for k in keys:
        v = cfg.get(k)
        if v is None:
            continue
        s = str(v).strip()
        if s:
            return s
    return ""


EXCHANGE_CONFIG_ROOT_OVERLAY_KEYS = (
    "enable_demo_trading",
    "enableDemoTrading",
    "simulated_trading",
    "simulatedTrading",
    "use_testnet",
    "is_testnet",
    "isTestnet",
    "sandbox",
    "paper_trading",
    "paperTrading",
    "network",
    "environment",
    "env",
    "base_url",
    "baseUrl",
    "futures_base_url",
    "futuresBaseUrl",
)


def merge_root_exchange_config_overlay(*, root: dict[str, Any], exchange_config: dict[str, Any]) -> dict[str, Any]:
    out = dict(exchange_config or {})
    if not isinstance(root, dict):
        return out
    for k in EXCHANGE_CONFIG_ROOT_OVERLAY_KEYS:
        if k in root:
            out[k] = root[k]
    return out


def exchange_demo_mode_enabled(cfg: dict[str, Any]) -> bool:
    if not isinstance(cfg, dict):
        return False
    env = str(cfg.get("network") or cfg.get("environment") or cfg.get("env") or "").strip().lower()
    if env in ("testnet", "sandbox", "demo", "paper", "simulate", "simulation"):
        return True
    for k in (
        "enable_demo_trading",
        "enableDemoTrading",
        "simulated_trading",
        "simulatedTrading",
        "use_testnet",
        "is_testnet",
        "isTestnet",
        "sandbox",
        "paper_trading",
        "paperTrading",
        "paper",
        "is_paper",
    ):
        v = cfg.get(k)
        if v is None:
            continue
        if isinstance(v, bool) and v:
            return True
        if isinstance(v, (int, float)) and int(v) == 1:
            return True
        if isinstance(v, str) and str(v).strip().lower() in ("true", "1", "yes", "on"):
            return True
    return False


def _demo_enabled(cfg: dict[str, Any]) -> bool:
    return exchange_demo_mode_enabled(cfg)


def _lazy_import_okx():
    global OkxClient
    if OkxClient is None:
        try:
            from backend.src.apps.trading.infrastructure.live_trading.okx import OkxClient as _OkxClient

            OkxClient = _OkxClient
        except ImportError:
            pass
    return OkxClient


def _lazy_import_bybit():
    global BybitClient
    if BybitClient is None:
        try:
            from backend.src.apps.trading.infrastructure.live_trading.bybit import BybitClient as _BybitClient

            BybitClient = _BybitClient
        except ImportError:
            pass
    return BybitClient


def create_client(exchange_config: dict[str, Any], *, market_type: str = "swap") -> BaseRestClient:
    if not isinstance(exchange_config, dict):
        raise LiveTradingError("Invalid exchange_config")
    exchange_id = _get(exchange_config, "exchange_id", "exchangeId").lower()
    api_key = _get(exchange_config, "api_key", "apiKey")
    secret_key = _get(exchange_config, "secret_key", "secret")
    passphrase = _get(exchange_config, "passphrase", "password")

    mt = (
        (market_type or exchange_config.get("market_type") or exchange_config.get("defaultType") or "swap")
        .strip()
        .lower()
    )
    if mt in ("futures", "future", "perp", "perpetual"):
        mt = "swap"

    is_demo = _demo_enabled(exchange_config)

    if exchange_id == "binance":
        spot_broker_id = _get(exchange_config, "spot_broker_id", "spotBrokerId", "broker_id", "brokerId") or "A2NAPZAC"
        futures_broker_id = (
            _get(exchange_config, "futures_broker_id", "futuresBrokerId", "broker_id", "brokerId") or "HBpUbQjT"
        )
        if mt == "spot":
            default_url = "https://testnet.binance.vision" if is_demo else "https://api.binance.com"
            base_url = _get(exchange_config, "base_url", "baseUrl") or default_url
            return BinanceSpotClient(
                api_key=api_key,
                secret_key=secret_key,
                base_url=base_url,
                enable_demo_trading=is_demo,
                broker_id=spot_broker_id,
            )
        default_url = "https://testnet.binancefuture.com" if is_demo else "https://fapi.binance.com"
        base_url = _get(exchange_config, "base_url", "baseUrl") or default_url
        return BinanceFuturesClient(
            api_key=api_key,
            secret_key=secret_key,
            base_url=base_url,
            enable_demo_trading=is_demo,
            broker_id=futures_broker_id,
        )

    if exchange_id == "okx":
        OkxClientCls = _lazy_import_okx()
        if OkxClientCls is None:
            raise LiveTradingError("OKX client module not available")
        base_url = _get(exchange_config, "base_url", "baseUrl") or "https://www.okx.com"
        broker_code = "56fa80b0ce8cBCDE"
        return OkxClientCls(
            api_key=api_key,
            secret_key=secret_key,
            passphrase=passphrase,
            base_url=base_url,
            broker_code=broker_code,
            simulated_trading=is_demo,
        )

    if exchange_id == "bitget":
        base_url = _get(exchange_config, "base_url", "baseUrl") or "https://api.bitget.com"
        channel_api_code = _get(exchange_config, "channel_api_code", "channelApiCode") or "qvz9x"
        if mt == "spot":
            return BitgetSpotClient(
                api_key=api_key,
                secret_key=secret_key,
                passphrase=passphrase,
                base_url=base_url,
                channel_api_code=channel_api_code,
                simulated_trading=is_demo,
            )
        return BitgetMixClient(
            api_key=api_key,
            secret_key=secret_key,
            passphrase=passphrase,
            base_url=base_url,
            channel_api_code=channel_api_code,
            simulated_trading=is_demo,
        )

    if exchange_id == "bybit":
        BybitClientCls = _lazy_import_bybit()
        if BybitClientCls is None:
            raise LiveTradingError("Bybit client module not available")
        default_bybit = "https://api-testnet.bybit.com" if is_demo else "https://api.bybit.com"
        base_url = _get(exchange_config, "base_url", "baseUrl") or default_bybit
        category = "spot" if mt == "spot" else "linear"
        recv_window_ms = int(exchange_config.get("recv_window_ms") or exchange_config.get("recvWindow") or 12000)
        broker_referer = _get(exchange_config, "bybit_referer", "broker_referer", "brokerReferer") or "Ri001020"
        hedge_mode_raw = exchange_config.get("hedge_mode")
        if hedge_mode_raw is None:
            hedge_mode_raw = exchange_config.get("hedgeMode")
        if hedge_mode_raw is None:
            hedge_mode_raw = exchange_config.get("position_mode") or exchange_config.get("positionMode")
        hedge_mode = False
        if isinstance(hedge_mode_raw, bool):
            hedge_mode = hedge_mode_raw
        else:
            hedge_mode = str(hedge_mode_raw or "").strip().lower() in ("true", "1", "yes", "hedge", "both_side")
        return BybitClientCls(
            api_key=api_key,
            secret_key=secret_key,
            base_url=base_url,
            category=category,
            recv_window_ms=recv_window_ms,
            broker_referer=broker_referer,
            hedge_mode=hedge_mode,
        )

    raise LiveTradingError(f"Unsupported exchange_id: {exchange_id}")


def query_fee_rate(
    exchange_config: dict[str, Any],
    symbol: str,
    market_type: str = "swap",
) -> dict[str, float] | None:
    try:
        client = create_client(exchange_config, market_type=market_type)
        return client.get_fee_rate(symbol, market_type=market_type)
    except Exception as e:
        logger.debug(f"query_fee_rate failed for {symbol}: {e}")
        return None
