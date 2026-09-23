"""
paper_trade_service.py
=====================
模拟交易业务逻辑 Service 层。

从 paper_trade_router.py 提取而来，Router 仅做参数校验 + 调用本模块。
"""

import logging
from collections import defaultdict
from datetime import datetime
from uuid import uuid4

from backend.src.db.engine import SessionLocal
from backend.src.db.models.paper_trade import PaperAccount, PaperOrder, PaperPosition
from backend.src.shared.core.helpers import (
    json_dumps as _json_dump,
)
from backend.src.shared.core.helpers import (
    json_loads as _json_load,
)
from backend.src.shared.core.helpers import (
    utc_now_iso as _utc_now,
)

logger = logging.getLogger(__name__)

# ── 内存引擎缓存 {account_id: (MatchingEngine, OrderManager, PortfolioManager)} ─────────
_engines: dict[str, tuple] = {}


# ── 迁移辅助 ──────────────────────────────────────────────────────────────


def init_paper_trade_db() -> None:
    """初始化模拟交易数据。数据已在 unified.db 中，旧 DB 已删除。"""
    pass


# ── 文本修复辅助 ──────────────────────────────────────────────────────────


def _repair_text(value: str | None) -> str | None:
    if value is None or not isinstance(value, str):
        return value
    cleaned = value.strip().replace("\x00", "")
    if not cleaned:
        return cleaned

    repair_candidates = [
        ("latin1", "gbk"),
        ("latin1", "utf-8"),
        ("cp1252", "gbk"),
        ("cp1252", "utf-8"),
    ]
    for src_encoding, dst_encoding in repair_candidates:
        try:
            # Use errors='replace' to handle characters that can't be encoded
            # by the source encoding (e.g. Chinese chars in latin-1/cp1252)
            repaired = cleaned.encode(src_encoding, errors="replace").decode(dst_encoding)
        except Exception as _exc:
            logger.exception("Suppressed error in paper_trade_service")
            continue
        if repaired != cleaned and repaired and any("\u4e00" <= ch <= "\u9fff" for ch in repaired):
            return repaired

    return cleaned


def _normalize_account_name(value: str) -> str:
    cleaned = _repair_text(value) or ""
    safe_name = cleaned.encode("utf-8", errors="replace").decode("utf-8")
    return safe_name.strip() or "模拟账户"


# ── ORM 数据访问辅助 ──────────────────────────────────────────────────────


def _serialize_account(s: PaperAccount) -> dict:
    return {
        "id": s.id,
        "user_id": s.user_id,
        "name": _normalize_account_name(s.name),
        "initial_cash": float(s.initial_cash or 0),
        "current_cash": float(s.current_cash or 0),
        "strategy_id": s.strategy_id,
        "strategy_name": _repair_text(s.strategy_name),
        "strategy_code": s.strategy_code,
        "strategy_params": _json_load(s.strategy_params, {}),
        "created_at": s.created_at,
        "updated_at": s.updated_at,
    }


def _serialize_order(o: PaperOrder) -> dict:
    return {
        "id": o.id,
        "account_id": o.account_id,
        "symbol": o.symbol,
        "side": o.side,
        "order_type": o.order_type,
        "quantity": float(o.quantity or 0),
        "price": float(o.price) if o.price is not None else None,
        "stop_price": float(o.stop_price) if o.stop_price is not None else None,
        "status": o.status,
        "filled_qty": float(o.filled_qty or 0),
        "avg_fill_price": float(o.avg_fill_price or 0),
        "commission": float(o.commission or 0),
        "reject_reason": o.reject_reason,
        "created_at": o.created_at,
        "updated_at": o.updated_at,
        "filled_at": o.filled_at,
        "biz_req_no": getattr(o, "biz_req_no", None),
    }


def _get_account(db, account_id: str, user_id: str) -> PaperAccount | None:
    return db.query(PaperAccount).filter(PaperAccount.id == account_id, PaperAccount.user_id == user_id).first()


def _persist_order_to_db(db, order) -> None:
    """将引擎 Order 对象持久化为 PaperOrder ORM。"""

    def _val(attr, default=None):
        v = getattr(order, attr, default)
        if v is None:
            return default
        if hasattr(v, "value"):
            return v.value
        if hasattr(v, "isoformat"):
            return v.isoformat()
        return float(v) if isinstance(v, int | float) else v

    existing = db.get(PaperOrder, order.id)
    if existing:
        existing.symbol = order.symbol
        existing.side = _val("side")
        existing.order_type = _val("order_type")
        existing.quantity = float(order.quantity)
        existing.price = float(order.price) if order.price is not None else None
        existing.stop_price = float(order.stop_price) if order.stop_price is not None else None
        existing.status = _val("status")
        existing.filled_qty = float(order.filled_qty or 0)
        existing.avg_fill_price = float(order.avg_fill_price or 0)
        existing.commission = float(order.commission or 0)
        existing.reject_reason = order.reject_reason
        existing.updated_at = _val("updated_at", _utc_now())
        existing.filled_at = _val("filled_at")
    else:
        db.add(
            PaperOrder(
                id=order.id,
                account_id=order.account_id,
                symbol=order.symbol,
                side=_val("side"),
                order_type=_val("order_type"),
                quantity=float(order.quantity),
                price=float(order.price) if order.price is not None else None,
                stop_price=float(order.stop_price) if order.stop_price is not None else None,
                status=_val("status"),
                filled_qty=float(order.filled_qty or 0),
                avg_fill_price=float(order.avg_fill_price or 0),
                commission=float(order.commission or 0),
                reject_reason=order.reject_reason,
                created_at=_val("created_at", _utc_now()),
                updated_at=_val("updated_at", _utc_now()),
                filled_at=_val("filled_at"),
                biz_req_no=getattr(order, "biz_req_no", None),
            )
        )


def _sync_account_cash(db, account_id: str) -> None:
    if account_id not in _engines:
        return
    _, _, pm = _engines[account_id]
    acct = db.get(PaperAccount, account_id)
    if acct:
        acct.current_cash = float(pm.cash)
        acct.updated_at = _utc_now()


def _sync_positions(db, account_id: str) -> None:
    if account_id not in _engines:
        return
    _, _, pm = _engines[account_id]
    db.query(PaperPosition).filter(PaperPosition.account_id == account_id).delete(synchronize_session=False)
    now = _utc_now()
    for position in pm._positions.values():
        existing = (
            db.query(PaperPosition)
            .filter(
                PaperPosition.account_id == account_id,
                PaperPosition.symbol == position.symbol,
            )
            .first()
        )
        if existing:
            existing.quantity = float(position.quantity)
            existing.avg_cost = float(position.avg_cost)
            existing.realized_pnl = float(position.realized_pnl)
            existing.last_price = float(position.last_price)
            existing.updated_at = now
        else:
            db.add(
                PaperPosition(
                    account_id=account_id,
                    symbol=position.symbol,
                    quantity=float(position.quantity),
                    avg_cost=float(position.avg_cost),
                    realized_pnl=float(position.realized_pnl),
                    last_price=float(position.last_price),
                    updated_at=now,
                )
            )


def _restore_engine_from_db(db, account_id: str, initial_cash: float):
    from backend.src.apps.trading.infrastructure.paper_trade_engine import (
        MatchingEngine,
        OrderManager,
        PortfolioManager,
    )
    from backend.src.apps.trading.infrastructure.paper_trade_engine.order_manager import (
        Order,
        OrderSide,
        OrderStatus,
        OrderType,
    )
    from backend.src.apps.trading.infrastructure.paper_trade_engine.portfolio_manager import Position

    pm = PortfolioManager(account_id=account_id, initial_cash=initial_cash)
    om = OrderManager()
    engine = MatchingEngine(order_manager=om, portfolio_manager=pm)

    positions = db.query(PaperPosition).filter(PaperPosition.account_id == account_id).all()
    for pos_row in positions:
        pos = Position(pos_row.symbol)
        pos.quantity = float(pos_row.quantity or 0)
        pos.avg_cost = float(pos_row.avg_cost or 0)
        pos.realized_pnl = float(pos_row.realized_pnl or 0)
        pos.last_price = float(pos_row.last_price or 0)
        pm._positions[pos_row.symbol] = pos

    orders = (
        db.query(PaperOrder).filter(PaperOrder.account_id == account_id).order_by(PaperOrder.created_at.desc()).all()
    )
    for o_row in orders:
        order = Order(
            id=o_row.id,
            account_id=o_row.account_id,
            symbol=o_row.symbol,
            side=OrderSide(o_row.side),
            order_type=OrderType(o_row.order_type),
            quantity=float(o_row.quantity or 0),
            price=float(o_row.price) if o_row.price is not None else None,
            stop_price=float(o_row.stop_price) if o_row.stop_price is not None else None,
            status=OrderStatus(o_row.status),
            filled_qty=float(o_row.filled_qty or 0),
            avg_fill_price=float(o_row.avg_fill_price or 0),
            commission=float(o_row.commission or 0),
            reject_reason=o_row.reject_reason,
            created_at=datetime.fromisoformat(o_row.created_at),
            updated_at=datetime.fromisoformat(o_row.updated_at),
            filled_at=datetime.fromisoformat(o_row.filled_at) if o_row.filled_at else None,
        )
        om._orders[order.id] = order

    acct = db.get(PaperAccount, account_id)
    if acct:
        pm.cash = float(acct.current_cash or initial_cash)

    _engines[account_id] = (engine, om, pm)
    return _engines[account_id]


def _get_or_create_engine(account_id: str, initial_cash: float = 100000):
    """获取或创建账户撮合引擎实例"""
    if account_id not in _engines:
        with SessionLocal() as db:
            acct = db.get(PaperAccount, account_id)
            if acct:
                return _restore_engine_from_db(db, account_id, initial_cash)

        from backend.src.apps.trading.infrastructure.paper_trade_engine import (
            MatchingEngine,
            OrderManager,
            PortfolioManager,
        )

        pm = PortfolioManager(account_id=account_id, initial_cash=initial_cash)
        om = OrderManager()
        engine = MatchingEngine(order_manager=om, portfolio_manager=pm)
        _engines[account_id] = (engine, om, pm)
    return _engines[account_id]


# ── 公开 Service 方法 ──────────────────────────────────────────────────────


def list_accounts(user_id: str) -> list[dict]:
    """获取用户所有模拟账户"""
    with SessionLocal() as db:
        rows = (
            db.query(PaperAccount)
            .filter(PaperAccount.user_id == user_id)
            .order_by(PaperAccount.created_at.desc())
            .all()
        )
        return [_serialize_account(s) for s in rows]


def create_account(
    user_id: str,
    name: str,
    initial_cash: float,
    strategy_id: str | None = None,
    strategy_name: str | None = None,
    strategy_code: str | None = None,
    strategy_params: dict | None = None,
) -> dict:
    """创建模拟账户"""
    now = _utc_now()
    params = strategy_params or {}
    with SessionLocal() as db:
        acct = PaperAccount(
            id=str(uuid4()),
            user_id=user_id,
            name=_normalize_account_name(name),
            initial_cash=initial_cash,
            current_cash=initial_cash,
            strategy_id=strategy_id,
            strategy_name=_repair_text(strategy_name),
            strategy_code=strategy_code,
            strategy_params=_json_dump(params),
            created_at=now,
            updated_at=now,
        )
        db.add(acct)
        db.commit()
        db.refresh(acct)
        _get_or_create_engine(acct.id, initial_cash)
        return _serialize_account(acct)


def delete_account(user_id: str, account_id: str) -> dict:
    """删除模拟账户及其关联数据"""
    with SessionLocal() as db:
        acct = _get_account(db, account_id, user_id)
        if not acct:
            raise ValueError("账户不存在或无权访问")

        db.query(PaperPosition).filter(PaperPosition.account_id == account_id).delete(synchronize_session=False)
        db.query(PaperOrder).filter(PaperOrder.account_id == account_id).delete(synchronize_session=False)
        db.delete(acct)
        db.commit()
        _engines.pop(account_id, None)
        return {"deleted": True, "id": account_id}


def get_account_detail(user_id: str, account_id: str) -> dict:
    """获取账户详情 + 持仓快照"""
    with SessionLocal() as db:
        acct = _get_account(db, account_id, user_id)
        if not acct:
            raise ValueError("账户不存在或无权访问")

        acct_data = _serialize_account(acct)
        if account_id not in _engines:
            _get_or_create_engine(account_id, acct_data["initial_cash"])
        _, _, pm = _engines[account_id]
        snapshot = pm.snapshot()
        return {**acct_data, "snapshot": snapshot}


def submit_order(
    user_id: str,
    account_id: str,
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: float | None = None,
    stop_price: float | None = None,
    current_price: float | None = None,
    biz_req_no: str | None = None,
) -> dict:
    """提交模拟订单（立即撮合）。

    幂等：客户端提供 biz_req_no 时，同账户内重复提交返回既有订单（不重复成交）；
    唯一索引 uq_quant_paper_orders_biz_req 兜底并发竞态。
    """
    with SessionLocal() as db:
        acct = _get_account(db, account_id, user_id)
        if not acct:
            raise ValueError("账户不存在或无权访问")

        # 幂等重放：biz_req_no 已存在 → 返回既有订单
        if biz_req_no:
            replay = (
                db.query(PaperOrder)
                .filter(PaperOrder.account_id == account_id, PaperOrder.biz_req_no == biz_req_no)
                .first()
            )
            if replay:
                logger.info(
                    "[paper] idempotent replay: account=%s biz_req_no=%s order=%s", account_id, biz_req_no, replay.id
                )
                return _serialize_order(replay)

        initial_cash = float(acct.initial_cash or 100000)

        engine, _, _ = _get_or_create_engine(account_id, initial_cash)
        try:
            order = engine.submit_order(
                account_id=account_id,
                symbol=symbol,
                side=side,
                order_type=order_type,
                quantity=quantity,
                price=price,
                stop_price=stop_price,
                current_price=current_price,
            )
        except ValueError as e:
            raise ValueError(str(e))  # noqa: B904

        order.biz_req_no = biz_req_no
        _persist_order_to_db(db, order)
        _sync_account_cash(db, account_id)
        _sync_positions(db, account_id)
        db.commit()
        return order.to_dict()


def list_orders(user_id: str, account_id: str, status: str | None = None) -> list[dict]:
    """获取订单列表"""
    with SessionLocal() as db:
        acct = _get_account(db, account_id, user_id)
        if not acct:
            raise ValueError("账户不存在")

        if account_id in _engines:
            _, om, _ = _engines[account_id]
            from backend.src.apps.trading.infrastructure.paper_trade_engine import OrderStatus

            status_enum = OrderStatus(status) if status else None
            orders = om.list_orders(account_id, status=status_enum)
            for order in orders:
                _persist_order_to_db(db, order)
            _sync_account_cash(db, account_id)
            db.commit()
            return [o.to_dict() for o in orders]

        query = db.query(PaperOrder).filter(PaperOrder.account_id == account_id)
        if status:
            query = query.filter(PaperOrder.status == status)
        rows = query.order_by(PaperOrder.created_at.desc()).limit(200).all()
        return [_serialize_order(o) for o in rows]


def cancel_order(user_id: str, account_id: str, order_id: str) -> dict:
    """撤单"""
    with SessionLocal() as db:
        acct = _get_account(db, account_id, user_id)
        if not acct:
            raise ValueError("账户不存在")
        if account_id not in _engines:
            raise ValueError("账户引擎未加载，请先获取账户详情")

        _, om, _ = _engines[account_id]
        order = om.cancel_order(order_id)
        if not order:
            raise ValueError("订单不存在或已完成，无法撤单")
        _persist_order_to_db(db, order)
        db.commit()
        return order.to_dict()


def update_prices(user_id: str, account_id: str, prices: dict[str, float]) -> dict:
    """推送最新行情，触发挂单撮合"""
    with SessionLocal() as db:
        acct = _get_account(db, account_id, user_id)
        if not acct:
            raise ValueError("账户不存在或无权访问")
        if account_id not in _engines:
            raise ValueError("账户引擎未加载")

        engine, om, pm = _engines[account_id]
        engine.update_prices(prices)
        for order in om.list_orders(account_id):
            _persist_order_to_db(db, order)
        _sync_account_cash(db, account_id)
        _sync_positions(db, account_id)
        db.commit()
        snapshot = pm.snapshot()
        return snapshot


def get_positions(user_id: str, account_id: str) -> list[dict]:
    """获取当前持仓"""
    with SessionLocal() as db:
        acct = _get_account(db, account_id, user_id)
        if not acct:
            raise ValueError("账户不存在")
        if account_id not in _engines:
            _get_or_create_engine(account_id, float(acct.initial_cash or 100000))

        _, _, pm = _engines[account_id]
        return pm.list_positions()


def get_account_analysis(user_id: str, account_id: str) -> dict:
    """获取模拟交易实例的完整分析数据"""
    with SessionLocal() as db:
        acct = _get_account(db, account_id, user_id)
        if not acct:
            raise ValueError("账户不存在或无权访问")
        acct_data = _serialize_account(acct)

        if account_id not in _engines:
            _get_or_create_engine(account_id, float(acct_data.get("initial_cash", 100000)))

        _, om, pm = _engines[account_id]
        snapshot = pm.snapshot()
        all_orders = om.list_orders(account_id)
        initial_cash = float(acct_data.get("initial_cash", 100000))

        equity_curve, drawdown_curve, metrics = _build_equity_and_trade_stats(
            account_id,
            initial_cash,
            all_orders,
            snapshot,
        )

        if equity_curve:
            latest_point = equity_curve[-1]
            total_assets = float(latest_point.get("total_assets", initial_cash))
        else:
            total_assets = float(snapshot.get("total_equity", initial_cash))

        filled_orders = [o for o in all_orders if o.status.value == "filled"]

        trades = []
        cum_pnl = 0.0
        for i, o in enumerate(filled_orders):
            pnl = getattr(o, "realized_pnl", 0) or 0
            cum_pnl += pnl
            trade_time = getattr(o, "filled_at", None) or getattr(o, "created_at", None)
            trades.append(
                {
                    "id": i + 1,
                    "datetime": trade_time.isoformat() if hasattr(trade_time, "isoformat") else str(trade_time),
                    "symbol": o.symbol,
                    "direction": o.side.value if hasattr(o.side, "value") else o.side,
                    "price": o.avg_fill_price or o.price or 0,
                    "size": o.quantity,
                    "value": round((o.avg_fill_price or o.price or 0) * o.quantity, 2),
                    "commission": o.commission or 0,
                    "pnl": round(pnl, 2),
                    "cumulative_pnl": round(cum_pnl, 2),
                }
            )

        return {
            "task_id": account_id,
            "strategy_id": acct_data.get("strategy_id"),
            "strategy_name": acct_data.get("strategy_name") or acct_data.get("name", ""),
            "strategy_code": acct_data.get("strategy_code"),
            "strategy_params": acct_data.get("strategy_params") or {},
            "symbol": "multi",
            "metrics": metrics,
            "equity_curve": equity_curve,
            "drawdown_curve": drawdown_curve,
            "trades": trades,
            "created_at": acct_data.get("created_at", ""),
            "total_assets": total_assets,
        }


def get_monthly_returns(user_id: str, account_id: str) -> dict:
    """获取模拟交易月度收益表"""
    with SessionLocal() as db:
        acct = _get_account(db, account_id, user_id)
        if not acct:
            raise ValueError("账户不存在")
        acct_data = _serialize_account(acct)

        if account_id not in _engines:
            _get_or_create_engine(account_id, float(acct_data.get("initial_cash", 100000)))

        _, om, _ = _engines[account_id]
        all_orders = om.list_orders(account_id)
        filled = [o for o in all_orders if o.status.value == "filled"]

        monthly: dict[str, float] = defaultdict(float)
        for o in filled:
            trade_time = getattr(o, "filled_at", None) or getattr(o, "created_at", None)
            key = trade_time.strftime("%Y-%m") if hasattr(trade_time, "strftime") else str(trade_time)[:7]
            monthly[key] += getattr(o, "realized_pnl", 0) or 0

        returns = []
        years_set = set()
        initial = float(acct_data.get("initial_cash", 100000))
        for key in sorted(monthly.keys()):
            year, month = key.split("-")
            years_set.add(int(year))
            pnl = monthly[key]
            returns.append(
                {
                    "year": int(year),
                    "month": int(month),
                    "return": round((pnl / initial * 100) if initial > 0 else 0, 4),
                    "pnl": round(pnl, 2),
                }
            )

        return {"years": sorted(years_set), "items": returns}


def get_all_engine_metrics() -> dict[str, float]:
    """获取所有引擎的聚合指标（供告警系统使用）。"""
    from backend.src.apps.trading.infrastructure.paper_trade_engine import PortfolioManager

    metrics_map: dict[str, float] = {}
    for _, engine_tuple in _engines.items():
        if len(engine_tuple) != 3:
            continue
        _, _, pm = engine_tuple
        if not isinstance(pm, PortfolioManager):
            continue
        equity = float(pm.total_equity)
        initial_cash = float(pm.initial_cash or 0)
        total_return = (equity / initial_cash - 1.0) if initial_cash > 0 else 0.0
        drawdown = 0.0
        if getattr(pm, "equity_history", None):
            peak = initial_cash
            max_dd = 0.0
            for point in pm.equity_history:
                total_assets = float(point.get("total_assets") or peak)
                peak = max(peak, total_assets)
                if peak > 0:
                    max_dd = min(max_dd, total_assets / peak - 1.0)
            drawdown = abs(max_dd)

        metrics_map.setdefault("total_return", total_return)
        metrics_map["total_return"] = min(metrics_map["total_return"], total_return)
        metrics_map.setdefault("daily_return", total_return)
        metrics_map["daily_return"] = min(metrics_map["daily_return"], total_return)
        metrics_map.setdefault("max_drawdown", drawdown)
        metrics_map["max_drawdown"] = max(metrics_map["max_drawdown"], drawdown)
        metrics_map.setdefault("drawdown_duration", float(len(getattr(pm, "equity_history", []) or [])))
        metrics_map["drawdown_duration"] = max(
            metrics_map["drawdown_duration"], float(len(getattr(pm, "equity_history", []) or []))
        )
    return metrics_map


def get_metric(metric: str, metrics_map: dict[str, float] | None = None) -> float | None:
    """根据指标名获取对应值（供告警系统使用）。"""
    if metrics_map is None:
        metrics_map = get_all_engine_metrics()
    return metrics_map.get(metric)


# ── 内部绩效计算 ──────────────────────────────────────────────────────────


def _build_equity_and_trade_stats(
    account_id: str, initial_cash: float, orders: list, current_snapshot: dict | None = None
) -> tuple[list[dict], list[dict], dict]:
    """基于成交订单重建权益曲线、回撤曲线与绩效指标。"""
    filled_orders = [
        o for o in orders if getattr(getattr(o, "status", None), "value", getattr(o, "status", None)) == "filled"
    ]
    filled_orders = sorted(
        filled_orders,
        key=lambda o: getattr(o, "filled_at", None) or getattr(o, "updated_at", None) or getattr(o, "created_at", None),
    )

    if not filled_orders:
        final_assets = (
            float(current_snapshot.get("total_equity", initial_cash)) if current_snapshot else float(initial_cash)
        )
        total_return = ((final_assets - float(initial_cash)) / float(initial_cash) * 100) if initial_cash > 0 else 0.0
        return (
            [],
            [],
            {
                "initial_capital": float(initial_cash),
                "final_assets": round(final_assets, 2),
                "total_return": round(total_return, 2),
                "annual_return": 0.0,
                "max_drawdown": 0.0,
                "sharpe_ratio": 0.0,
                "sortino_ratio": 0.0,
                "calmar_ratio": 0.0,
                "volatility": 0.0,
                "var_95": 0.0,
                "cvar_95": 0.0,
                "win_rate": 0.0,
                "trade_count": 0,
            },
        )

    cash = float(initial_cash)
    positions: dict[str, dict[str, float]] = defaultdict(lambda: {"quantity": 0.0, "avg_cost": 0.0, "last_price": 0.0})
    equity_curve: list[dict] = []
    running_peak = float(initial_cash)
    drawdown_curve: list[dict] = []
    closed_trade_returns: list[float] = []
    closed_trade_count = 0
    win_count = 0

    for order in filled_orders:
        timestamp = (
            getattr(order, "filled_at", None)
            or getattr(order, "updated_at", None)
            or getattr(order, "created_at", None)
        )
        if timestamp is None:
            continue
        date_key = timestamp.date().isoformat() if hasattr(timestamp, "date") else str(timestamp)[:10]
        symbol = order.symbol
        qty = float(getattr(order, "filled_qty", 0) or getattr(order, "quantity", 0) or 0)
        price = float(getattr(order, "avg_fill_price", 0) or getattr(order, "price", 0) or 0)
        commission = float(getattr(order, "commission", 0) or 0)
        side = getattr(getattr(order, "side", None), "value", getattr(order, "side", ""))
        pos = positions[symbol]

        if side == "buy":
            total_cost = pos["avg_cost"] * pos["quantity"] + price * qty
            pos["quantity"] += qty
            pos["avg_cost"] = total_cost / pos["quantity"] if pos["quantity"] > 0 else 0.0
            cash -= price * qty + commission
            pos["last_price"] = price
        elif side == "sell":
            sell_qty = min(qty, pos["quantity"])
            pnl = (price - pos["avg_cost"]) * sell_qty - commission
            cash += price * sell_qty - commission
            pos["quantity"] -= sell_qty
            pos["realized_pnl"] = pos.get("realized_pnl", 0) + pnl
            closed_trade_returns.append(pnl)
            closed_trade_count += 1
            if pnl > 0:
                win_count += 1
            if pos["quantity"] <= 1e-8:
                pos["quantity"] = 0.0
            pos["last_price"] = price
        else:
            continue

        total_equity = cash
        for p in positions.values():
            total_equity += p["quantity"] * p["last_price"]

        equity_curve.append(
            {
                "date": date_key,
                "total_assets": round(total_equity, 2),
                "cash": round(cash, 2),
                "position_value": round(total_equity - cash, 2),
                "daily_return": round(
                    ((total_equity - running_peak) / running_peak * 100) if running_peak > 0 else 0, 4
                ),
            }
        )

        if total_equity > running_peak:
            running_peak = total_equity
        drawdown = ((total_equity - running_peak) / running_peak * 100) if running_peak > 0 else 0
        drawdown_curve.append({"date": date_key, "drawdown": round(drawdown, 4)})

    final_total = equity_curve[-1]["total_assets"] if equity_curve else float(initial_cash)
    total_return = ((final_total - initial_cash) / initial_cash * 100) if initial_cash > 0 else 0.0

    def _metric_number(key: str, scale: float = 1.0, digits: int = 4) -> float:
        val = getattr(current_snapshot or {}, key, None)
        if val is not None:
            return round(float(val) * scale, digits)
        return 0.0

    final_assets = _metric_number("total_equity", 1.0, 2) or final_total

    metrics = {
        "initial_capital": round(float(initial_cash), 2),
        "final_assets": round(final_assets, 2),
        "total_return": round(total_return, 2),
        "win_rate": round(win_count / closed_trade_count * 100, 2) if closed_trade_count > 0 else 0.0,
        "trade_count": closed_trade_count,
        "annual_return": _metric_number("annual_return", 1.0, 2),
        "max_drawdown": _metric_number("max_drawdown", 1.0, 2),
        "sharpe_ratio": _metric_number("sharpe_ratio", 1.0, 4),
        "sortino_ratio": _metric_number("sortino_ratio", 1.0, 4),
        "calmar_ratio": _metric_number("calmar_ratio", 1.0, 4),
        "volatility": _metric_number("volatility", 1.0, 4),
        "var_95": _metric_number("var_95", 1.0, 4),
        "cvar_95": _metric_number("cvar_95", 1.0, 4),
    }
    return equity_curve, drawdown_curve, metrics
