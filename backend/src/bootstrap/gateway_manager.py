from __future__ import annotations

import contextlib
import logging
import os
import threading
import time
from dataclasses import dataclass, field
from typing import Any

from backend.src.apps.market_data.infrastructure.easyxt.core.api import EasyXT
from backend.src.shared.core.gateway_maturity import (
    StrategyMaturityError,
    get_maturity_validator,
)

logger = logging.getLogger(__name__)

GATEWAY_ENGINE_UNAVAILABLE_MESSAGE = "服务端明确提示引擎不可用"


@dataclass
class GatewaySession:
    gateway_key: str
    exchange: str
    account_id: str = ""
    strategy_name: str = ""
    asset_type: str = ""
    easyxt: EasyXT | None = None
    status: str = "idle"
    error_msg: str = ""
    connected_at: float = field(default_factory=time.time)
    last_heartbeat: float = field(default_factory=time.time)
    tick_count: int = 0
    order_count: int = 0
    market_connection: str = "disconnected"
    trade_connection: str = "disconnected"
    symbols: list[str] = field(default_factory=list)
    strategies: list[str] = field(default_factory=list)
    recent_errors: list[dict[str, Any]] = field(default_factory=list)
    instances: list[str] = field(default_factory=list)
    ref_count: int = 1
    credentials: dict[str, Any] = field(default_factory=dict)

    @property
    def is_connected(self) -> bool:
        return self.status == "running" and self.easyxt is not None and bool(self.easyxt.trade.is_connected)


class GatewayManager:
    _sessions: dict[str, GatewaySession] = {}
    _lock = threading.RLock()

    @staticmethod
    def get_now_ts() -> float:
        return time.time()

    @classmethod
    def build_health_info(cls, session: GatewaySession) -> dict[str, Any]:
        now = cls.get_now_ts()
        hb_age = (now - session.last_heartbeat) if session.last_heartbeat > 0 else None
        return {
            "gateway_key": session.gateway_key,
            "strategy_name": session.strategy_name,
            "exchange": session.exchange,
            "asset_type": session.asset_type,
            "account_id": session.account_id,
            "state": session.status,
            "is_healthy": session.is_connected and (hb_age is not None and hb_age < 60),
            "market_connection": session.market_connection,
            "trade_connection": session.trade_connection,
            "uptime_sec": max(0.0, now - session.connected_at),
            "strategy_count": len(session.strategies),
            "symbol_count": len(session.symbols),
            "tick_count": session.tick_count,
            "order_count": session.order_count,
            "heartbeat_age_sec": round(hb_age, 1) if hb_age is not None else None,
            "ref_count": session.ref_count,
            "instances": session.instances,
            "recent_errors": session.recent_errors[-5:],
        }

    @classmethod
    def connect(cls, gateway_key: str, exchange: str, credentials: dict[str, Any]) -> GatewaySession:
        with cls._lock:
            if gateway_key in cls._sessions:
                cls.disconnect(gateway_key)

            account_id = (
                credentials.get("account_id")
                or credentials.get("user_id")
                or credentials.get("api_key", "")[:8]
                or "unknown"
            )

            # ── P0 修复：Gateway 连接前校验策略成熟度 ──
            strategy_id = credentials.get("strategy_id")
            strategy_name = credentials.get("strategy_name", "")
            maturity_skip_reason = ""
            if strategy_id:
                try:
                    validator = get_maturity_validator()
                    maturity_result = validator.check(
                        strategy_id=int(strategy_id),
                        strategy_status=credentials.get("strategy_status"),
                        backtest_metrics=credentials.get("backtest_metrics"),
                    )
                    if not maturity_result.is_valid:
                        raise StrategyMaturityError(
                            strategy_id=int(strategy_id),
                            current_status=maturity_result.current_status or "unknown",
                            required_status=maturity_result.required_status or "live_ready",
                            message=maturity_result.message,
                        )
                    logger.info(
                        "[GatewayManager] 策略 %s (ID=%s) 通过实盘成熟度校验: %s",
                        strategy_name,
                        strategy_id,
                        maturity_result.message,
                    )
                except StrategyMaturityError:
                    raise
                except Exception as exc:
                    # 成熟度校验非致命错误时记录但放行（避免阻塞开发/测试环境）
                    maturity_skip_reason = f"成熟度校验异常(已放行): {exc}"
                    logger.warning("[GatewayManager] %s", maturity_skip_reason)

            session = GatewaySession(
                gateway_key=gateway_key,
                exchange=exchange,
                account_id=account_id,
                asset_type=cls._get_asset_type(exchange),
                strategy_name=strategy_name,
                credentials=dict(credentials),
                status="starting",
                market_connection="connecting",
                trade_connection="connecting",
            )
            if maturity_skip_reason:
                session.recent_errors.append({"source": "maturity_check", "message": maturity_skip_reason})
            cls._sessions[gateway_key] = session

        try:
            easyxt = EasyXT(account_id=account_id)
            session.easyxt = easyxt
            session.market_connection = "connected" if easyxt.status().get("data_connected") else "disconnected"

            if exchange in {"QMT", "XTQUANT", "CTP", "IB_WEB"}:
                qmt_path = cls._normalize_qmt_path(credentials.get("qmt_path") or credentials.get("path") or "")
                connected = easyxt.init_trade(account_id=account_id, qmt_path=qmt_path)
                session.trade_connection = "connected" if connected else "error"
                session.status = "running" if connected else "error"
                session.error_msg = "" if connected else f"{exchange} Gateway 连接失败"
            else:
                session.trade_connection = "connected"
                session.status = "running"

            if session.status == "error":
                session.recent_errors.append({"source": "connect", "message": session.error_msg})

            session.last_heartbeat = time.time()
            return session
        except Exception as exc:
            session.status = "error"
            session.trade_connection = "error"
            session.error_msg = cls._normalize_connect_error(exchange, exc)
            session.recent_errors.append({"source": "connect", "message": session.error_msg})
            return session

    @classmethod
    def disconnect(cls, gateway_key: str) -> None:
        with cls._lock:
            session = cls._sessions.pop(gateway_key, None)
        if not session or not session.easyxt:
            return
        try:
            trader = session.easyxt.trade
            if trader and trader.is_connected and getattr(trader, "_trader", None):
                with contextlib.suppress(Exception):
                    trader._trader.stop()
        except Exception as _exc:
            logger.exception("Suppressed error in gateway_manager")
            pass

    @classmethod
    def get_session(cls, gateway_key: str) -> GatewaySession | None:
        with cls._lock:
            return cls._sessions.get(gateway_key)

    @classmethod
    def list_sessions(cls) -> list[GatewaySession]:
        with cls._lock:
            return list(cls._sessions.values())

    @classmethod
    def heartbeat(cls, gateway_key: str, stats: dict[str, Any] | None = None) -> GatewaySession:
        session = cls._require_session(gateway_key)
        session.last_heartbeat = time.time()
        if stats:
            if "tick_count" in stats:
                session.tick_count = int(stats["tick_count"] or 0)
            if "order_count" in stats:
                session.order_count = int(stats["order_count"] or 0)
            if isinstance(stats.get("symbols"), list):
                session.symbols = [str(item) for item in stats["symbols"]]
            if isinstance(stats.get("strategies"), list):
                session.strategies = [str(item) for item in stats["strategies"]]
            if isinstance(stats.get("errors"), list):
                session.recent_errors.extend(stats["errors"])
                session.recent_errors = session.recent_errors[-20:]
        return session

    @classmethod
    def get_positions(cls, gateway_key: str) -> list[dict[str, Any]]:
        session = cls._require_connected_session(gateway_key)
        return session.easyxt.get_positions_detailed()

    @classmethod
    def get_account(cls, gateway_key: str) -> dict[str, Any]:
        session = cls._require_connected_session(gateway_key)
        return session.easyxt.get_account_detailed()

    @classmethod
    def get_orders(cls, gateway_key: str) -> list[dict[str, Any]]:
        session = cls._require_connected_session(gateway_key)
        return session.easyxt.get_orders()

    @classmethod
    def submit_order(
        cls, gateway_key: str, symbol: str, volume: int, side: str, price: float = 0.0, order_type: str = "MARKET"
    ) -> dict[str, Any]:
        session = cls._require_connected_session(gateway_key)
        if side == "buy":
            order_id = session.easyxt.buy(symbol=symbol, volume=volume, price=price, order_type=order_type)
        else:
            order_id = session.easyxt.sell(symbol=symbol, volume=volume, price=price, order_type=order_type)
        session.order_count += 1 if order_id else 0
        session.last_heartbeat = time.time()
        return {
            "order_id": order_id,
            "side": side,
            "symbol": symbol,
            "volume": volume,
            "price": price,
            "success": bool(order_id),
        }

    @classmethod
    def cancel_order(cls, gateway_key: str, order_id: str | int) -> bool:
        session = cls._require_connected_session(gateway_key)
        try:
            normalized_order_id = int(order_id)
        except (TypeError, ValueError):
            normalized_order_id = order_id
        return bool(session.easyxt.cancel_order(normalized_order_id))

    @classmethod
    def set_stop_loss(
        cls, gateway_key: str, symbol: str, trigger_price: float, volume: int, remark: str = ""
    ) -> str | None:
        session = cls._require_connected_session(gateway_key)
        return session.easyxt.set_stop_loss(symbol, trigger_price, volume, remark)

    @classmethod
    def set_stop_profit(
        cls, gateway_key: str, symbol: str, trigger_price: float, volume: int, remark: str = ""
    ) -> str | None:
        session = cls._require_connected_session(gateway_key)
        return session.easyxt.set_stop_profit(symbol, trigger_price, volume, remark)

    @classmethod
    def get_condition_orders(cls, gateway_key: str, symbol: str | None = None) -> list[dict[str, Any]]:
        session = cls._require_connected_session(gateway_key)
        return session.easyxt.get_condition_orders(symbol)

    @classmethod
    def cancel_condition_order(cls, gateway_key: str, condition_id: str) -> bool:
        session = cls._require_connected_session(gateway_key)
        return bool(session.easyxt.cancel_condition_order(condition_id))

    @classmethod
    def get_risk_params(cls, gateway_key: str) -> dict[str, Any]:
        """获取风控参数（含日累计盈亏）"""
        session = cls._require_connected_session(gateway_key)
        return session.easyxt.get_risk_params()

    @classmethod
    def set_risk_params(cls, gateway_key: str, **params):
        """设置风控参数"""
        session = cls._require_connected_session(gateway_key)
        session.easyxt.set_risk_params(**params)

    @classmethod
    def _require_session(cls, gateway_key: str) -> GatewaySession:
        session = cls.get_session(gateway_key)
        if not session:
            raise ValueError(f"Gateway 不存在: {gateway_key}")
        return session

    @classmethod
    def _require_connected_session(cls, gateway_key: str) -> GatewaySession:
        session = cls._require_session(gateway_key)
        if not session.easyxt or not session.easyxt.trade.is_connected:
            raise ValueError(f"Gateway 未连接交易接口: {gateway_key}")
        return session

    @staticmethod
    def _normalize_connect_error(exchange: str, error: Exception) -> str:
        message = str(error or "").strip()
        lowered = message.lower()

        if "engine unavailable" in lowered or "引擎不可用" in message or "服务不可用" in message:
            return GATEWAY_ENGINE_UNAVAILABLE_MESSAGE

        if not message or "连接 qmt 失败" in message or "交易接口连接失败" in message:
            return f"{exchange} Gateway 连接失败"

        return message

    @staticmethod
    def _normalize_qmt_path(path: str) -> str:
        normalized = str(path or "").strip().strip('"')
        if not normalized:
            return normalized

        lowered = normalized.lower().replace("\\", "/")
        if lowered.endswith(".exe"):
            normalized = os.path.dirname(normalized)
            lowered = normalized.lower().replace("\\", "/")

        if lowered.endswith("/bin.x64"):
            return normalized

        if "/bin.x64/" in lowered:
            return normalized[: lowered.rfind("/bin.x64") + len("/bin.x64")]

        return normalized

    @staticmethod
    def _get_asset_type(exchange: str) -> str:
        mapping = {
            "QMT": "股票",
            "XTQUANT": "股票",
            "CTP": "期货",
            "IB_WEB": "股票/期权/期货",
            "BINANCE": "加密货币",
            "OKX": "加密货币",
        }
        return mapping.get(exchange, "其他")
