"""
DB helpers for recording live trades and maintaining local position snapshots.

Uses SQLAlchemy ORM against unified.db tables:
- quant_strategy_positions — 策略持仓快照
- quant_strategy_trades    — 策略交易流水
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import select

from backend.src.db.engine import get_sync_session
from backend.src.db.models.live_trade import QuantStrategyPosition, QuantStrategyTrade

logger = logging.getLogger(__name__)


def normalize_strategy_symbol(symbol: str) -> str:
    s = str(symbol or "").strip().upper().replace("-", "")
    if not s:
        return ""
    if "/" in s:
        return s
    for quote in ("USDT", "USDC", "USD", "BUSD", "EUR"):
        if s.endswith(quote) and len(s) > len(quote):
            return f"{s[: -len(quote)]}/{quote}"
    return s


def apply_fill_to_local_position(
    *,
    strategy_id: str,
    symbol: str,
    signal_type: str,
    filled: float,
    avg_price: float,
    user_id: str = "",
) -> tuple[float | None, dict[str, Any] | None]:
    """Apply a fill to the local position snapshot.

    根据信号类型更新持仓：
    - buy/long: 加仓，更新加权平均成本
    - sell/short: 减仓/平仓，计算已实现盈亏
    - close: 全部平仓
    """
    now = datetime.now().isoformat()
    sym = normalize_strategy_symbol(symbol)

    try:
        with get_sync_session() as db:
            pos = db.execute(
                select(QuantStrategyPosition).where(
                    QuantStrategyPosition.strategy_id == strategy_id,
                    QuantStrategyPosition.symbol == sym,
                )
            ).scalar_one_or_none()

            if pos is None:
                # 首次建仓
                if signal_type.lower() in ("buy", "long"):
                    pos = QuantStrategyPosition(
                        strategy_id=strategy_id,
                        symbol=sym,
                        user_id=user_id,
                        quantity=filled,
                        avg_cost=avg_price,
                        realized_pnl=0.0,
                        unrealized_pnl=0.0,
                        updated_at=now,
                    )
                    db.add(pos)
                    db.flush()
                    return filled, _pos_to_dict(pos)
                else:
                    logger.warning("apply_fill: no position to reduce for %s/%s", strategy_id, sym)
                    return None, None

            qty = pos.quantity
            cost = pos.avg_cost

            if signal_type.lower() in ("buy", "long"):
                # 加仓：加权平均成本
                new_qty = qty + filled
                new_cost = (qty * cost + filled * avg_price) / new_qty if new_qty else 0.0
                pos.quantity = new_qty
                pos.avg_cost = new_cost
                pos.unrealized_pnl = 0.0  # 需要最新市价才能算，这里暂置0
                pos.updated_at = now
            elif signal_type.lower() in ("sell", "short", "close"):
                # 减仓/平仓
                close_qty = min(filled, qty)
                realized = (avg_price - cost) * close_qty
                new_qty = qty - close_qty
                pos.realized_pnl += realized
                pos.updated_at = now

                if new_qty <= 0:
                    # 全部平仓
                    db.delete(pos)
                    db.flush()
                    return 0.0, {
                        "strategy_id": strategy_id,
                        "symbol": sym,
                        "quantity": 0,
                        "realized_pnl": pos.realized_pnl,
                    }
                else:
                    pos.quantity = new_qty
                    pos.unrealized_pnl = 0.0
            else:
                logger.warning("apply_fill: unknown signal_type=%s", signal_type)
                return qty, _pos_to_dict(pos)

            db.flush()
            return pos.quantity, _pos_to_dict(pos)

    except Exception as e:
        logger.error("apply_fill_to_local_position failed: %s", e)
        return None, None


def record_trade(
    *,
    strategy_id: str,
    symbol: str,
    trade_type: str,
    price: float,
    amount: float,
    commission: float = 0.0,
    commission_ccy: str = "",
    profit: float | None = None,
    user_id: str = "",
) -> None:
    """Record a trade in the database."""
    now = datetime.now().isoformat()
    sym = normalize_strategy_symbol(symbol)

    try:
        with get_sync_session() as db:
            trade = QuantStrategyTrade(
                id=uuid.uuid4().hex[:16],
                strategy_id=strategy_id,
                symbol=sym,
                user_id=user_id,
                trade_type=trade_type,
                price=price,
                amount=amount,
                commission=commission,
                commission_ccy=commission_ccy,
                profit=profit,
                created_at=now,
            )
            db.add(trade)
            db.flush()
            logger.info("record_trade: strategy_id=%s symbol=%s type=%s qty=%.4f", strategy_id, sym, trade_type, amount)
    except Exception as e:
        logger.error("record_trade failed: %s", e)


def _pos_to_dict(pos: QuantStrategyPosition) -> dict[str, Any]:
    return {
        "strategy_id": pos.strategy_id,
        "symbol": pos.symbol,
        "quantity": pos.quantity,
        "avg_cost": pos.avg_cost,
        "realized_pnl": pos.realized_pnl,
        "unrealized_pnl": pos.unrealized_pnl,
        "updated_at": pos.updated_at,
    }
