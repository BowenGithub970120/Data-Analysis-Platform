"""
EasyXT 交易接口：实盘交易、高级交易、龙虎榜、资金流向、板块数据
"""

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from backend.src.apps.system.api.easyxt.helpers import get_easyxt_client

logger = logging.getLogger(__name__)

router = APIRouter()


# ── Pydantic 模型 ────────────────────────────────────────────────────────────


class TradeRequest(BaseModel):
    symbol: str
    volume: int
    price: float = 0.0
    order_type: str = "MARKET"


class BatchTradeRequest(BaseModel):
    orders: list[dict[str, Any]]


class ConnectRequest(BaseModel):
    path: str
    account_id: str


class SimulationRequest(BaseModel):
    initial_capital: float = 1000000.0


class ConditionOrderRequest(BaseModel):
    symbol: str
    trigger_price: float
    volume: int
    condition_type: str = "stop_loss"  # stop_loss, stop_profit, trailing_stop
    trailing_pct: float = 0.05
    remark: str = ""


# ══════════════════════════════════════════════════════════════════════════════
# 实盘交易（需 QMT）
# ══════════════════════════════════════════════════════════════════════════════


@router.post("/trade/init")
async def init_trade(request: ConnectRequest):
    """初始化交易接口"""
    try:
        client = get_easyxt_client()
        success = client.init_trade(request.account_id, request.path)
        return {"data": {"connected": success}, "error": None, "message": "连接成功" if success else "连接失败"}
    except Exception as e:
        logger.error("操作失败: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="操作失败") from e


@router.post("/trade/connect")
async def connect_qmt(request: ConnectRequest):
    """连接 QMT 实盘账户"""
    try:
        client = get_easyxt_client()
        success = client.init_trade(request.account_id, request.path)
        if success:
            account = client.get_account()
            return {"data": {"connected": True, **account}, "error": None, "message": "QMT 连接成功"}
        return {"data": {"connected": False}, "error": "连接失败", "message": "QMT 连接失败，请检查路径和账户ID"}
    except Exception as e:
        logger.error("[EasyXT] QMT连接失败: %s", e)
        return {"data": {"connected": False}, "error": "连接失败", "message": "QMT 连接失败"}


@router.post("/trade/disconnect")
async def disconnect_qmt():
    """断开 QMT 连接"""
    try:
        client = get_easyxt_client()
        if hasattr(client, "_trade"):
            client._trade.is_connected = False
        return {"data": {"connected": False}, "error": None, "message": "已断开连接"}
    except Exception as _exc:
        logger.exception("Suppressed error in trade")
        return {"data": {"connected": False}, "error": "断开连接失败", "message": "断开连接失败"}


@router.post("/trade/simulation")
async def use_simulation_account(request: SimulationRequest = None):
    """切换到模拟账户（不连接QMT）"""
    try:
        # 使用模拟账户数据
        sim_account = {
            "connected": True,
            "account_id": "SIMULATION",
            "account_type": "simulation",
            "available_cash": request.initial_capital if request else 1000000.0,
            "market_value": 0,
            "total_assets": request.initial_capital if request else 1000000.0,
        }
        return {"data": sim_account, "error": None, "message": "已切换到模拟账户"}
    except Exception as _exc:
        logger.exception("Suppressed error in trade")
        return {"data": {"connected": False}, "error": "切换失败", "message": "切换失败"}


@router.get("/trade/account")
async def get_account():
    """获取账户资金"""
    try:
        client = get_easyxt_client()
        if not client._trade.is_connected:
            raise HTTPException(status_code=400, detail="QMT 未连接，请先调用 /api/easyxt/trade/init")
        return {"data": client.get_account(), "error": None, "message": "success"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("操作失败: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="操作失败") from e


@router.get("/trade/positions")
async def get_positions():
    """获取持仓"""
    try:
        client = get_easyxt_client()
        if not client._trade.is_connected:
            raise HTTPException(status_code=400, detail="QMT 未连接")
        return {"data": client.get_positions(), "error": None, "message": "success"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("操作失败: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="操作失败") from e


@router.post("/trade/buy")
async def buy(request: TradeRequest):
    """买入"""
    try:
        client = get_easyxt_client()
        if not client._trade.is_connected:
            raise HTTPException(status_code=400, detail="QMT 未连接")
        order_id = client.buy(request.symbol, request.volume, request.price, request.order_type)
        return {"data": {"order_id": order_id}, "error": None, "message": "success" if order_id else "下单失败"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("操作失败: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="操作失败") from e


@router.post("/trade/sell")
async def sell(request: TradeRequest):
    """卖出"""
    try:
        client = get_easyxt_client()
        if not client._trade.is_connected:
            raise HTTPException(status_code=400, detail="QMT 未连接")
        order_id = client.sell(request.symbol, request.volume, request.price, request.order_type)
        return {"data": {"order_id": order_id}, "error": None, "message": "success" if order_id else "下单失败"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("操作失败: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="操作失败") from e


@router.post("/trade/batch")
async def batch_order(request: BatchTradeRequest):
    """批量下单"""
    try:
        client = get_easyxt_client()
        if not client._trade.is_connected:
            raise HTTPException(status_code=400, detail="QMT 未连接")
        results = client.batch_order(request.orders)
        return {"data": {"results": results}, "error": None, "message": "success"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("操作失败: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="操作失败") from e


@router.post("/trade/cancel/{order_id}")
async def cancel_order(order_id: int):
    """撤单"""
    try:
        client = get_easyxt_client()
        if not client._trade.is_connected:
            raise HTTPException(status_code=400, detail="QMT 未连接")
        success = client.cancel_order(order_id)
        return {"data": {"success": success}, "error": None, "message": "撤单成功" if success else "撤单失败"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("操作失败: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="操作失败") from e


# ══════════════════════════════════════════════════════════════════════════════
# 高级交易
# ══════════════════════════════════════════════════════════════════════════════


@router.post("/advanced/condition-order")
async def set_condition_order(request: ConditionOrderRequest):
    """设置条件单"""
    try:
        client = get_easyxt_client()
        if not client._trade.is_connected:
            raise HTTPException(status_code=400, detail="QMT 未连接")

        if request.condition_type == "stop_loss":
            cond_id = client.set_stop_loss(request.symbol, request.trigger_price, request.volume, request.remark)
        elif request.condition_type == "stop_profit":
            cond_id = client.set_stop_profit(request.symbol, request.trigger_price, request.volume, request.remark)
        elif request.condition_type == "trailing_stop":
            cond_id = client.set_trailing_stop(
                request.symbol, request.trigger_price, request.volume, request.trailing_pct, request.remark
            )
        else:
            raise HTTPException(status_code=400, detail=f"未知条件单类型: {request.condition_type}")

        return {"data": {"condition_id": cond_id}, "error": None, "message": "success" if cond_id else "设置失败"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("操作失败: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="操作失败") from e


@router.get("/advanced/condition-orders")
async def get_condition_orders(symbol: str | None = Query(None)):
    """获取条件单列表"""
    try:
        client = get_easyxt_client()
        if not client._trade.is_connected:
            raise HTTPException(status_code=400, detail="QMT 未连接")
        orders = client.get_condition_orders(symbol)
        return {"data": orders, "error": None, "message": "success"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("操作失败: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="操作失败") from e


@router.delete("/advanced/condition-order/{condition_id}")
async def cancel_condition_order(condition_id: str):
    """取消条件单"""
    try:
        client = get_easyxt_client()
        if not client._trade.is_connected:
            raise HTTPException(status_code=400, detail="QMT 未连接")
        success = client.cancel_condition_order(condition_id)
        return {"data": {"success": success}, "error": None, "message": "取消成功" if success else "取消失败"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("操作失败: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="操作失败") from e


@router.get("/advanced/account-detailed")
async def get_account_detailed():
    """获取详细账户信息"""
    try:
        client = get_easyxt_client()
        if not client._trade.is_connected:
            raise HTTPException(status_code=400, detail="QMT 未连接")
        return {"data": client.get_account_detailed(), "error": None, "message": "success"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("操作失败: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="操作失败") from e


@router.get("/advanced/positions-detailed")
async def get_positions_detailed():
    """获取详细持仓"""
    try:
        client = get_easyxt_client()
        if not client._trade.is_connected:
            raise HTTPException(status_code=400, detail="QMT 未连接")
        return {"data": client.get_positions_detailed(), "error": None, "message": "success"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("操作失败: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="操作失败") from e


@router.get("/advanced/today-trades")
async def get_today_trades():
    """获取当日成交"""
    try:
        client = get_easyxt_client()
        if not client._trade.is_connected:
            raise HTTPException(status_code=400, detail="QMT 未连接")
        return {"data": client.get_today_trades(), "error": None, "message": "success"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("操作失败: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="操作失败") from e


@router.get("/advanced/risk-params")
async def get_risk_params():
    """获取当前风控参数（含日累计盈亏）"""
    try:
        client = get_easyxt_client()
        if not client._trade.is_connected:
            raise HTTPException(status_code=400, detail="QMT 未连接")
        params = client.get_risk_params()
        return {"data": params, "error": None, "message": "success"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("操作失败: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="操作失败") from e


@router.post("/advanced/risk-params")
async def set_risk_params(
    max_single_order_value: float = Query(100000),
    max_daily_loss: float = Query(5000),
    max_position_pct: float = Query(0.3),
):
    """设置风控参数"""
    try:
        client = get_easyxt_client()
        if not client._trade.is_connected:
            raise HTTPException(status_code=400, detail="QMT 未连接")
        client.set_risk_params(
            max_single_order_value=max_single_order_value,
            max_daily_loss=max_daily_loss,
            max_position_pct=max_position_pct,
        )
        return {"data": None, "error": None, "message": "风控参数已设置"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("操作失败: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="操作失败") from e


# ══════════════════════════════════════════════════════════════════════════════
# 龙虎榜
# ══════════════════════════════════════════════════════════════════════════════


@router.get("/market/dragon-tiger")
async def get_dragon_tiger_list(date: str | None = Query(None, description="日期 YYYY-MM-DD")):
    """获取每日龙虎榜"""
    try:
        from backend.src.apps.market_data.infrastructure.easyxt.core.dragon_tiger import get_dragon_tiger

        dt = get_dragon_tiger()
        data = dt.get_daily_list(date)
        return {"data": data, "error": None, "message": "success", "count": len(data)}
    except Exception as e:
        logger.warning("[EasyXT] 龙虎榜查询失败: %s", e)
        return {"data": [], "error": "功能暂不可用", "message": "龙虎榜功能不可用"}


@router.get("/market/dragon-tiger/history")
async def get_stock_dragon_tiger_history(
    symbol: str = Query(..., description="股票代码"),
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    count: int = Query(10),
):
    """获取个股历史龙虎榜"""
    try:
        from backend.src.apps.market_data.infrastructure.easyxt.core.dragon_tiger import get_dragon_tiger

        dt = get_dragon_tiger()
        data = dt.get_stock_history(symbol, start_date, end_date, count)
        return {"data": data, "error": None, "message": "success", "count": len(data)}
    except Exception as e:
        logger.warning("[EasyXT] 个股龙虎榜查询失败: %s", e)
        return {"data": [], "error": "功能暂不可用", "message": "龙虎榜功能不可用"}


@router.get("/market/dragon-tiger/institutional-rank")
async def get_institutional_rank(
    date: str | None = Query(None),
    top_n: int = Query(50),
):
    """获取机构席位龙虎榜排行"""
    try:
        from backend.src.apps.market_data.infrastructure.easyxt.core.dragon_tiger import get_dragon_tiger

        dt = get_dragon_tiger()
        data = dt.get_institutional_rank(date, top_n)
        return {"data": data, "error": None, "message": "success", "count": len(data)}
    except Exception as e:
        logger.warning("[EasyXT] 机构席位排行查询失败: %s", e)
        return {"data": [], "error": "功能暂不可用", "message": "功能不可用"}


@router.get("/market/dragon-tiger/broker-rank")
async def get_broker_rank(
    date: str | None = Query(None),
    top_n: int = Query(30),
):
    """获取营业部席位龙虎榜排行"""
    try:
        from backend.src.apps.market_data.infrastructure.easyxt.core.dragon_tiger import get_dragon_tiger

        dt = get_dragon_tiger()
        data = dt.get_broker_rank(date, top_n)
        return {"data": data, "error": None, "message": "success", "count": len(data)}
    except Exception as e:
        logger.warning("[EasyXT] 营业部席位排行查询失败: %s", e)
        return {"data": [], "error": "功能暂不可用", "message": "功能不可用"}


# ══════════════════════════════════════════════════════════════════════════════
# 资金流向
# ══════════════════════════════════════════════════════════════════════════════


@router.get("/market/money-flow")
async def get_stock_money_flow(symbol: str = Query(..., description="股票代码")):
    """获取个股资金流向"""
    try:
        from backend.src.apps.market_data.infrastructure.easyxt.core.money_flow import get_money_flow

        mf = get_money_flow()
        data = mf.get_stock_money_flow(symbol)
        return {"data": data, "error": None, "message": "success"}
    except Exception as e:
        logger.warning("[EasyXT] 资金流向查询失败 [%s]: %s", symbol, e)
        return {"data": None, "error": "功能暂不可用", "message": "资金流向功能不可用"}


@router.get("/market/money-flow/market")
async def get_market_money_flow():
    """获取市场资金流向"""
    try:
        from backend.src.apps.market_data.infrastructure.easyxt.core.money_flow import get_money_flow

        mf = get_money_flow()
        data = mf.get_market_money_flow()
        return {"data": data, "error": None, "message": "success"}
    except Exception as e:
        logger.warning("[EasyXT] 市场资金流向查询失败: %s", e)
        return {"data": None, "error": "功能暂不可用", "message": "功能不可用"}


@router.get("/market/money-flow/main-force-rank")
async def get_main_force_rank(top_n: int = Query(10)):
    """获取主力资金净流入排行"""
    try:
        from backend.src.apps.market_data.infrastructure.easyxt.core.money_flow import get_money_flow

        mf = get_money_flow()
        data = mf.get_main_force_flow(top_n)
        return {"data": data, "error": None, "message": "success", "count": len(data)}
    except Exception as e:
        logger.warning("[EasyXT] 主力资金排行查询失败: %s", e)
        return {"data": [], "error": "功能暂不可用", "message": "功能不可用"}


# ══════════════════════════════════════════════════════════════════════════════
# 板块数据
# ══════════════════════════════════════════════════════════════════════════════


@router.get("/market/sectors")
async def get_all_sectors(sector_type: str = Query("all", description="板块类型: concept, industry, all")):
    """获取所有板块列表"""
    try:
        from backend.src.apps.market_data.infrastructure.easyxt.core.sector_data import get_sector_data

        sd = get_sector_data()
        data = sd.get_all_sectors(sector_type)
        return {"data": data, "error": None, "message": "success", "count": len(data)}
    except Exception as e:
        logger.warning("[EasyXT] 板块列表查询失败: %s", e)
        return {"data": [], "error": "功能暂不可用", "message": "功能不可用"}


@router.get("/market/sector/stocks")
async def get_sector_stocks(sector_name: str = Query(..., description="板块名称")):
    """获取板块成分股"""
    try:
        from backend.src.apps.market_data.infrastructure.easyxt.core.sector_data import get_sector_data

        sd = get_sector_data()
        data = sd.get_sector_stocks(sector_name)
        return {"data": data, "error": None, "message": "success", "count": len(data)}
    except Exception as e:
        logger.warning("[EasyXT] 板块成分股查询失败 [%s]: %s", sector_name, e)
        return {"data": [], "error": "功能暂不可用", "message": "功能不可用"}


@router.get("/market/sector/hot")
async def get_hot_sectors(top_n: int = Query(10)):
    """获取热门板块排行"""
    try:
        from backend.src.apps.market_data.infrastructure.easyxt.core.sector_data import get_sector_data

        sd = get_sector_data()
        data = sd.get_hot_sectors(top_n)
        return {"data": data, "error": None, "message": "success", "count": len(data)}
    except Exception as e:
        logger.warning("[EasyXT] 热门板块查询失败: %s", e)
        return {"data": [], "error": "功能暂不可用", "message": "功能不可用"}


@router.get("/market/sector/industry-rank")
async def get_industry_rank(top_n: int = Query(20)):
    """获取行业涨跌幅排行"""
    try:
        from backend.src.apps.market_data.infrastructure.easyxt.core.sector_data import get_sector_data

        sd = get_sector_data()
        data = sd.get_industry_change_rank(top_n)
        return {"data": data, "error": None, "message": "success", "count": len(data)}
    except Exception as e:
        logger.warning("[EasyXT] 行业排行查询失败: %s", e)
        return {"data": [], "error": "功能暂不可用", "message": "功能不可用"}
