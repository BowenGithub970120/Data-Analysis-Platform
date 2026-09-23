"""
Gateway 业务域 Service 层
==========================

薄封装 GatewayManager，提供统一的业务逻辑编排。
"""

from __future__ import annotations

import logging
from typing import Any

from backend.src.bootstrap.gateway_manager import GatewayManager

logger = logging.getLogger(__name__)

# 支持的交易所类型
_ALLOWED_EXCHANGES = {"QMT", "XTQUANT", "CTP", "IB_WEB", "BINANCE", "OKX"}


class GatewayService:
    """Gateway 业务逻辑层。"""

    # --- 健康检查 ---

    def list_health(self) -> list[dict]:
        """获取所有 Gateway 会话的健康状态。"""
        sessions = GatewayManager.list_sessions()
        return [GatewayManager.build_health_info(s) for s in sessions]

    # --- 连接管理 ---

    def connect(self, req: dict[str, Any]) -> dict:
        """
        连接 Gateway。

        :param req: {"exchange_type": str, "credentials": dict}
        :returns: {"gateway_key": str, "message": str, "state": str, "account_id": str}
        :raises ValueError: 交易所类型不支持
        :raises RuntimeError: 连接失败（引擎不可用等）
        """
        exchange = req.get("exchange_type", "").upper()
        if exchange not in _ALLOWED_EXCHANGES:
            raise ValueError(f"Unsupported exchange type: {exchange}")

        cred = req.get("credentials", {})
        account_hint = cred.get("user_id", "") or cred.get("account_id", "") or str(cred.get("api_key", ""))[:8]
        gw_key = f"manual:{exchange.lower()}:{account_hint or 'unknown'}"

        session = GatewayManager.connect(gw_key, exchange, cred)

        if session.status == "error":
            detail = session.error_msg or f"{exchange} Gateway 连接失败"
            raise RuntimeError(detail)

        return {
            "gateway_key": gw_key,
            "message": f"{exchange} Gateway 已连接",
            "state": "connected",
            "account_id": session.account_id,
        }

    def disconnect(self, gateway_key: str) -> dict:
        """
        断开 Gateway 连接。

        :raises ValueError: Gateway 不存在
        """
        if not GatewayManager.get_session(gateway_key):
            raise ValueError(f"Gateway not found: {gateway_key}")
        GatewayManager.disconnect(gateway_key)
        return {
            "gateway_key": gateway_key,
            "message": "Gateway 已断开",
        }

    # --- 心跳 ---

    def heartbeat(self, gateway_key: str, body: dict | None = None) -> dict:
        """
        上报心跳。

        :raises ValueError: gateway_key 不存在
        """
        GatewayManager.heartbeat(gateway_key, body or {})
        return {"status": "ok", "timestamp": GatewayManager.get_now_ts()}

    # --- 账户 / 持仓 / 委托 ---

    def get_account(self, gateway_key: str) -> Any:
        """获取账户资金。"""
        return GatewayManager.get_account(gateway_key)

    def get_positions(self, gateway_key: str) -> Any:
        """获取持仓。"""
        return GatewayManager.get_positions(gateway_key)

    def get_orders(self, gateway_key: str) -> Any:
        """获取今日委托。"""
        return GatewayManager.get_orders(gateway_key)

    # --- 下单 / 撤单 ---

    def submit_order(self, gateway_key: str, order: dict) -> Any:
        """
        提交委托。

        :param order: {"symbol", "volume", "side", "price", "order_type"}
        """
        return GatewayManager.submit_order(
            gateway_key,
            order["symbol"],
            order["volume"],
            order["side"],
            order["price"],
            order["order_type"],
        )

    def cancel_order(self, gateway_key: str, order_id: str) -> bool:
        """撤单。"""
        return GatewayManager.cancel_order(gateway_key, order_id)

    # --- 条件单（止损/止盈）---

    def set_stop_loss(self, gateway_key: str, req: dict) -> str:
        """设置止损单，返回 condition_id。"""
        return GatewayManager.set_stop_loss(
            gateway_key, req["symbol"], req["trigger_price"], req["volume"], req.get("remark", "")
        )

    def set_stop_profit(self, gateway_key: str, req: dict) -> str:
        """设置止盈单，返回 condition_id。"""
        return GatewayManager.set_stop_profit(
            gateway_key, req["symbol"], req["trigger_price"], req["volume"], req.get("remark", "")
        )

    def get_condition_orders(self, gateway_key: str, symbol: str | None = None) -> Any:
        """获取条件单列表。"""
        return GatewayManager.get_condition_orders(gateway_key, symbol)

    def cancel_condition_order(self, gateway_key: str, condition_id: str) -> bool:
        """取消条件单。"""
        return GatewayManager.cancel_condition_order(gateway_key, condition_id)

    # --- 风控参数 ---

    def get_risk_params(self, gateway_key: str) -> dict[str, Any]:
        """获取风控参数（含日累计盈亏）。"""
        return GatewayManager.get_risk_params(gateway_key)

    def set_risk_params(self, gateway_key: str, params: dict[str, Any]) -> None:
        """设置风控参数。"""
        GatewayManager.set_risk_params(gateway_key, **params)


# ---------------------------------------------------------------------------
# FastAPI 依赖注入（单例模式）
# ---------------------------------------------------------------------------

_gateway_service: GatewayService | None = None


def get_gateway_service() -> GatewayService:
    """FastAPI 依赖：懒加载 GatewayService 单例。"""
    global _gateway_service
    if _gateway_service is None:
        _gateway_service = GatewayService()
    return _gateway_service
