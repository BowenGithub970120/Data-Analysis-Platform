"""
实时行情 API 路由。

支持行情订阅/取消订阅/批量查询/历史数据。
融合来源：backtrader_web-master/src/backend/app/api/realtime_data.py (262行, 7端点)

说明：当前为内存态模拟实现，生产环境应接入实际行情数据源
（如 AkShare / Tushare / 交易所 WebSocket）。
"""

import logging
import random
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from backend.src.shared.core.auth import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/realtime", tags=["realtime"], dependencies=[Depends(get_current_user)])

# ── 内存态订阅表 ──────────────────────────────────────────────────────────

# { user_id: { broker_id: { symbol: tick_data } } }
_subscriptions: dict[str, dict[str, dict[str, Any]]] = {}

# 模拟行情数据生成器（用于演示）
_mock_prices: dict[str, float] = {
    "BTC/USDT": 67500.0,
    "ETH/USDT": 3450.0,
    "000001.SH": 3250.15,
    "399001.SZ": 10850.30,
    "600519.SH": 1685.00,
    "AAPL": 178.50,
}


def _generate_tick(symbol: str) -> dict:
    """生成模拟 Tick 数据"""
    base = _mock_prices.get(symbol, 100.0)
    # 随机波动 ±0.5%
    change = base * (random.uniform(-0.005, 0.005))
    price = round(base + change, 2)
    _mock_prices[symbol] = price  # 更新基准价

    now = datetime.now(timezone.utc)
    return {
        "symbol": symbol,
        "price": price,
        "change_24h": round(change / base * 100, 2),
        "volume": random.randint(100, 10000),
        "high": round(price * 1.01, 2),
        "low": round(price * 0.99, 2),
        "open": round(price * 0.998, 2),
        "bid1": round(price - 0.01, 2),
        "ask1": round(price + 0.01, 2),
        "timestamp": now.isoformat(),
    }


class SubscribeRequest(BaseModel):
    broker_id: str = "default"
    symbols: list[str] = Field(..., min_length=1)


class UnsubscribeRequest(SubscribeRequest):
    pass


# ── 端点 ────────────────────────────────────────────────────────────────────


@router.post("/ticks/subscribe", summary="订阅实时行情")
def subscribe_ticks(req: SubscribeRequest, user_id: str = "default"):
    """订阅指定标的的实时行情推送。"""
    if user_id not in _subscriptions:
        _subscriptions[user_id] = {}

    broker_subs = _subscriptions[user_id].setdefault(req.broker_id, {})
    for sym in req.symbols:
        if sym not in broker_subs:
            broker_subs[sym] = _generate_tick(sym)

    return {
        "symbols": req.symbols,
        "broker_id": req.broker_id,
        "status": "subscribed",
        "message": f"已订阅 {len(req.symbols)} 个标的",
    }


@router.post("/ticks/unsubscribe", summary="取消订阅")
def unsubscribe_ticks(req: UnsubscribeRequest, user_id: str = "default"):
    """取消订阅。"""
    broker_subs = _subscriptions.get(user_id, {}).get(req.broker_id, {})
    for sym in req.symbols:
        broker_subs.pop(sym, None)
    return {
        "symbols": req.symbols,
        "broker_id": req.broker_id,
        "status": "unsubscribed",
    }


@router.get("/ticks", summary="获取最新行情")
def get_ticks(
    user_id: str = "default",
    broker_id: str | None = None,
    symbol: str | None = None,
):
    """
    获取最新 Tick 数据。
    - 指定 symbol：返回单个标的行情
    - 不指定：返回当前用户所有已订阅标的行情
    """
    all_subs = _subscriptions.get(user_id, {})

    if broker_id and broker_id not in all_subs:
        all_subs = {broker_id: all_subs.get(broker_id, {})}
    elif not broker_id:
        pass  # 使用全部
    else:
        all_subs = {broker_id: all_subs.get(broker_id, {})}

    if symbol:
        for subs in all_subs.values():
            if symbol in subs:
                # 刷新价格
                subs[symbol] = _generate_tick(symbol)
                return {"tick": subs[symbol]}
        # 未订阅则生成一次性的
        return {"tick": _generate_tick(symbol)}

    # 返回全部已订阅标的
    ticks = {}
    for _bid, subs in all_subs.items():
        for sym in subs:
            subs[sym] = _generate_tick(sym)
            ticks[f"{sym}"] = subs[sym]

    return {"ticks": ticks, "count": len(ticks)}


@router.get("/ticks/batch", summary="批量获取行情")
def get_ticks_batch(
    broker_id: str = Query("default"),
    symbols: str = Query(..., description="逗号分隔的标的列表"),
    user_id: str = "default",
):
    """批量获取指定标的列表的最新行情。"""
    sym_list = [s.strip() for s in symbols.split(",") if s.strip()]
    ticks = []
    for s in sym_list:
        ticks.append(_generate_tick(s))
    return {"broker_id": broker_id, "ticks": ticks}


@router.get("/ticks/historical", summary="历史行情数据")
def get_historical_ticks(
    broker_id: str = Query("default"),
    symbol: str = Query(..., description="如 BTC/USDT, 000001.SH"),
    start_date: str = Query(..., description="ISO 8601 开始日期"),
    end_date: str = Query(..., description="ISO 8601 结束日期"),
    frequency: str = Query("1d", description="1m | 5m | 1h | 1d"),
    user_id: str = "default",
):
    """获取历史 K 线数据。"""
    try:
        start_dt = datetime.fromisoformat(start_date)
        end_dt = datetime.fromisoformat(end_date)
    except ValueError as e:
        raise HTTPException(400, detail=f"Invalid date format: {e}")  # noqa: B904

    base = _mock_prices.get(symbol, 100.0)
    days = max((end_dt - start_dt).days, 1)
    freq_map = {"1m": 1440, "5m": 288, "1h": 24, "1d": 1}
    n_points = min(days * freq_map.get(frequency, 1), 500)

    ticks = []
    current = base * 0.95
    dt = start_dt
    for _ in range(n_points):
        change_pct = random.gauss(0.0005, 0.02)
        current *= 1 + change_pct
        o = current * (1 + random.uniform(-0.005, 0.005))
        h = current * (1 + abs(random.gauss(0, 0.015)))
        low = current * (1 - abs(random.gauss(0, 0.015)))
        c = current
        v = int(random.uniform(1000, 50000))

        ticks.append(
            {
                "datetime": dt.strftime("%Y-%m-%d %H:%M:%S" if frequency != "1d" else "%Y-%m-%d"),
                "open": round(o, 2),
                "high": round(h, 2),
                "low": round(low, 2),
                "close": round(c, 2),
                "volume": v,
            }
        )

        # 时间推进
        if frequency == "1d":
            dt += timedelta(days=1)
        elif frequency == "1h":
            dt += timedelta(hours=1)
        elif frequency == "5m":
            dt += timedelta(minutes=5)
        else:
            dt += timedelta(minutes=1)

        if dt > end_dt:
            break

    return {
        "symbol": symbol,
        "frequency": frequency,
        "start_date": start_date,
        "end_date": end_date,
        "ticks": ticks,
        "total": len(ticks),
    }
