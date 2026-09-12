"""
EasyXT 衍生品接口：期货数据、期权数据
"""

import logging

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from backend.src.apps.system.api.easyxt.helpers import _resolve_source, get_easyxt_client

logger = logging.getLogger(__name__)

router = APIRouter()


class TradeRequest(BaseModel):
    symbol: str
    volume: int
    price: float = 0.0
    order_type: str = "MARKET"


# ══════════════════════════════════════════════════════════════════════════════
# 期货数据接口
# ══════════════════════════════════════════════════════════════════════════════


@router.get("/futures/list")
async def get_futures_list(
    category: str = Query("futures", description="期货类别: futures, CZCE, DCE, SHFE, CFFEX"),
    source: str | None = Query(None, description="数据源：xtquant / akshare"),
):
    """获取期货合约列表"""
    try:
        client = get_easyxt_client(_resolve_source(source))
        data = client.get_futures_list(category)
        return {"data": data, "error": None, "message": "success", "count": len(data)}
    except Exception as e:
        logger.error("[EasyXT] 期货列表获取失败: %s", e)
        return {"data": [], "error": "获取失败", "message": "获取失败"}


@router.get("/futures/quote")
async def get_futures_quote(
    symbols: str = Query(..., description="期货代码列表，逗号分隔"),
    source: str | None = Query(None, description="数据源：xtquant / akshare"),
):
    """批量获取期货实时行情"""
    try:
        client = get_easyxt_client(_resolve_source(source))
        symbol_list = [s.strip() for s in symbols.split(",")]
        data = client.get_futures_quote(symbol_list)
        return {"data": data, "error": None, "message": "success", "count": len(data)}
    except Exception as e:
        logger.error("[EasyXT] 期货行情获取失败: %s", e)
        return {"data": {}, "error": "获取失败", "message": "获取失败"}


@router.get("/futures/kline")
async def get_futures_kline(
    symbol: str = Query(..., description="期货代码"),
    period: str = Query("1d", description="周期: 1d, 1m, 5m, 15m, 30m, 60m"),
    count: int = Query(100),
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    source: str | None = Query(None, description="数据源：xtquant / akshare"),
):
    """获取期货K线数据"""
    try:
        client = get_easyxt_client(_resolve_source(source))
        data = client.get_futures_kline(symbol, period, count, start_date, end_date)
        return {"data": data, "error": None, "message": "success", "count": len(data)}
    except Exception as e:
        logger.error("[EasyXT] 期货K线获取失败 [%s]: %s", symbol, e)
        return {"data": [], "error": "获取失败", "message": "获取失败"}


@router.get("/futures/positions")
async def get_futures_positions():
    """获取期货持仓（需QMT连接）"""
    try:
        client = get_easyxt_client()
        if not client._trade.is_connected:
            return {"data": [], "error": "QMT未连接", "message": "请先连接QMT"}
        data = client.get_futures_positions()
        return {"data": data, "error": None, "message": "success", "count": len(data)}
    except Exception as e:
        logger.error("[EasyXT] 期货持仓获取失败: %s", e)
        return {"data": [], "error": "获取失败", "message": "获取失败"}


@router.post("/futures/order")
async def place_futures_order(request: TradeRequest):
    """期货下单（需QMT连接）"""
    try:
        client = get_easyxt_client()
        if not client._trade.is_connected:
            raise HTTPException(status_code=400, detail="QMT 未连接")

        order_id = client.buy_futures(request.symbol, request.volume, request.price, request.order_type)
        return {"data": {"order_id": order_id}, "error": None, "message": "success" if order_id else "下单失败"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("[EasyXT] 期货下单失败: %s", e)
        return {"data": None, "error": "下单失败", "message": "下单失败"}


@router.post("/futures/cancel/{order_id}")
async def cancel_futures_order(order_id: int):
    """撤消期货订单"""
    try:
        client = get_easyxt_client()
        if not client._trade.is_connected:
            raise HTTPException(status_code=400, detail="QMT 未连接")
        success = client.cancel_futures_order(order_id)
        return {"data": {"success": success}, "error": None, "message": "撤单成功" if success else "撤单失败"}
    except HTTPException:
        raise
    except Exception as _exc:
        logger.exception("Suppressed error in derivatives")
        return {"data": None, "error": "撤单失败", "message": "撤单失败"}


# ══════════════════════════════════════════════════════════════════════════════
# 期权数据接口
# ══════════════════════════════════════════════════════════════════════════════


@router.get("/options/underlyings")
async def get_option_underlyings():
    """获取期权标的列表"""
    try:
        client = get_easyxt_client()
        data = client.get_option_underlying_list()
        return {"data": data, "error": None, "message": "success", "count": len(data)}
    except Exception as e:
        logger.error("[EasyXT] 期权标的列表获取失败: %s", e)
        return {"data": [], "error": "获取失败", "message": "获取失败"}


@router.get("/options/list")
async def get_option_list(
    underlying: str = Query("510300.XSHG", description="标的代码"),
    dedate: str | None = Query(None, description="到期日 YYYYMM"),
    opt_type: str = Query("ALL", description="期权类型: CALL, PUT, ALL"),
    source: str | None = Query(None, description="数据源：xtquant / akshare"),
):
    """获取期权合约列表"""
    try:
        client = get_easyxt_client(_resolve_source(source))
        data = client.get_option_list(underlying, dedate, opt_type)
        return {"data": data, "error": None, "message": "success", "count": len(data)}
    except Exception as e:
        logger.error("[EasyXT] 期权列表获取失败: %s", e)
        return {"data": [], "error": "获取失败", "message": "获取失败"}


@router.get("/options/quote")
async def get_options_quote(
    symbols: str = Query(..., description="期权代码列表，逗号分隔"),
    source: str | None = Query(None, description="数据源：xtquant / akshare"),
):
    """批量获取期权实时行情"""
    try:
        client = get_easyxt_client(_resolve_source(source))
        symbol_list = [s.strip() for s in symbols.split(",")]
        data = client.get_option_quote(symbol_list)
        return {"data": data, "error": None, "message": "success", "count": len(data)}
    except Exception as e:
        logger.error("[EasyXT] 期权行情获取失败: %s", e)
        return {"data": {}, "error": "获取失败", "message": "获取失败"}


@router.get("/options/kline")
async def get_option_kline(
    symbol: str = Query(..., description="期权代码"),
    period: str = Query("1d", description="周期: 1d, 1m, 5m, 15m, 30m"),
    count: int = Query(100),
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    source: str | None = Query(None, description="数据源：xtquant / akshare"),
):
    """获取期权K线数据"""
    try:
        client = get_easyxt_client(_resolve_source(source))
        data = client.get_option_kline(symbol, period, count, start_date, end_date)
        return {"data": data, "error": None, "message": "success", "count": len(data)}
    except Exception as e:
        logger.error("[EasyXT] 期权K线获取失败 [%s]: %s", symbol, e)
        return {"data": [], "error": "获取失败", "message": "获取失败"}


@router.get("/options/positions")
async def get_option_positions():
    """获取期权持仓（需QMT连接）"""
    try:
        client = get_easyxt_client()
        if not client._trade.is_connected:
            return {"data": [], "error": "QMT未连接", "message": "请先连接QMT"}
        data = client.get_option_positions()
        return {"data": data, "error": None, "message": "success", "count": len(data)}
    except Exception as e:
        logger.error("[EasyXT] 期权持仓获取失败: %s", e)
        return {"data": [], "error": "获取失败", "message": "获取失败"}


@router.post("/options/order")
async def place_option_order(request: TradeRequest):
    """期权下单（需QMT连接）"""
    try:
        client = get_easyxt_client()
        if not client._trade.is_connected:
            raise HTTPException(status_code=400, detail="QMT 未连接")

        order_id = client.buy_option(request.symbol, request.volume, request.price, request.order_type)
        return {"data": {"order_id": order_id}, "error": None, "message": "success" if order_id else "下单失败"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("[EasyXT] 期权下单失败: %s", e)
        return {"data": None, "error": "下单失败", "message": "下单失败"}


@router.post("/options/cancel/{order_id}")
async def cancel_option_order(order_id: int):
    """撤消期权订单"""
    try:
        client = get_easyxt_client()
        if not client._trade.is_connected:
            raise HTTPException(status_code=400, detail="QMT 未连接")
        success = client.cancel_option_order(order_id)
        return {"data": {"success": success}, "error": None, "message": "撤单成功" if success else "撤单失败"}
    except HTTPException:
        raise
    except Exception as _exc:
        logger.exception("Suppressed error in derivatives")
        return {"data": None, "error": "撤单失败", "message": "撤单失败"}
