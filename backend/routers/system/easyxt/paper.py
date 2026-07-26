"""
EasyXT 模拟交易接口（兼容层）
"""

import logging

from fastapi import APIRouter
from pydantic import BaseModel

logger = logging.getLogger(__name__)

router = APIRouter()


class PaperOrderRequest(BaseModel):
    symbol: str
    side: str  # buy / sell
    volume: int
    price: float | None = None


@router.get("/paper-trading/status")
async def get_paper_trading_status():
    """
    获取模拟交易状态（兼容接口）

    [WARN] 此接口为 EasyXT 兼容层，功能有限。
    推荐使用 /api/paper/* 系列接口，支持 SQLite 持久化、多账户等完整功能。
    """
    try:
        from backend.src.apps.market_data.infrastructure.easyxt.core.paper_trading import get_engine

        engine = get_engine()
        return {"data": engine.get_status(), "error": None, "message": "success"}
    except Exception as e:
        logger.error("[EasyXT] 模拟交易状态获取失败: %s", e)
        return {"data": None, "error": "获取失败", "message": "获取失败"}


@router.post("/paper-trading/order")
async def place_paper_order(request: PaperOrderRequest):
    """
    模拟下单（兼容接口）

    [WARN] 此接口为 EasyXT 兼容层，功能有限。
    推荐使用 /api/paper/* 系列接口，支持 SQLite 持久化、多账户等完整功能。
    """
    try:
        from backend.src.apps.market_data.infrastructure.easyxt.core.paper_trading import get_engine

        engine = get_engine()
        result = engine.place_order(request.symbol, request.side, request.volume, request.price)
        return {"data": result, "error": None, "message": "下单成功" if result.get("success") else "下单失败"}
    except Exception as e:
        logger.error("[EasyXT] 模拟下单失败: %s", e)
        return {"data": None, "error": "下单失败", "message": "下单失败"}


@router.post("/paper-trading/start")
async def start_paper_trading():
    """
    启动模拟交易（兼容接口）

    [WARN] 此接口为 EasyXT 兼容层。
    推荐使用 /api/paper/* 系列接口，支持 SQLite 持久化、多账户等完整功能。
    """
    try:
        from backend.src.apps.market_data.infrastructure.easyxt.core.paper_trading import get_engine

        engine = get_engine()
        engine.start()
        return {"data": {"is_running": True}, "error": None, "message": "模拟交易已启动"}
    except Exception as _exc:
        logger.exception("Suppressed error in paper")
        return {"data": None, "error": "启动失败", "message": "启动失败"}


@router.post("/paper-trading/stop")
async def stop_paper_trading():
    """
    停止模拟交易（兼容接口）

    [WARN] 此接口为 EasyXT 兼容层。
    推荐使用 /api/paper/* 系列接口，支持 SQLite 持久化、多账户等完整功能。
    """
    try:
        from backend.src.apps.market_data.infrastructure.easyxt.core.paper_trading import get_engine

        engine = get_engine()
        engine.stop()
        return {"data": {"is_running": False}, "error": None, "message": "模拟交易已停止"}
    except Exception as _exc:
        logger.exception("Suppressed error in paper")
        return {"data": None, "error": "停止失败", "message": "停止失败"}


@router.post("/paper-trading/reset")
async def reset_paper_trading():
    """
    重置模拟账户（兼容接口）

    [WARN] 此接口为 EasyXT 兼容层。
    推荐使用 /api/paper/* 系列接口，支持 SQLite 持久化、多账户等完整功能。
    """
    try:
        from backend.src.apps.market_data.infrastructure.easyxt.core.paper_trading import get_engine

        engine = get_engine()
        engine.reset()
        return {"data": {"is_running": False}, "error": None, "message": "账户已重置"}
    except Exception as _exc:
        logger.exception("Suppressed error in paper")
        return {"data": None, "error": "重置失败", "message": "重置失败"}
