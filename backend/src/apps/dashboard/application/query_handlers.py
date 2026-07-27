"""仪表盘聚合查询 - 编排多个服务层数据"""

from __future__ import annotations

import logging

from backend.src.apps.backtest.infrastructure.backtest_service import get_backtest_service
from backend.src.apps.monitor.infrastructure.notification_service import NotificationService
from backend.src.apps.strategies.infrastructure.strategy_service import get_strategy_service
from backend.src.apps.trading.infrastructure.paper_trade_service import list_accounts as list_paper_accounts

logger = logging.getLogger(__name__)


async def get_dashboard_overview(user_id: str) -> dict:
    """聚合仪表盘概览数据。

    并行调用 strategy / paper_trade / backtest / notification 四个服务，
    收集关键指标并返回统一结构。
    """
    overview: dict[str, object] = {
        "strategies": {"total": 0, "by_status": {}, "recent": []},
        "paper_trading": {"total_accounts": 0, "total_positions": 0, "total_pnl": 0.0},
        "backtest": {"total_runs": 0, "recent": []},
        "notifications": {"total_configs": 0, "recent_signals": []},
    }

    # ── 策略统计 ──
    try:
        svc = get_strategy_service()
        result = svc.list_strategies(user_id, limit=200)
        strategies = result.get("data", []) if isinstance(result, dict) else []
        overview["strategies"] = {
            "total": len(strategies),
            "by_status": _count_by_status(strategies),
            "recent": strategies[:5],
        }
    except Exception:
        logger.exception("Unexpected error in query_handlers")

        logger.warning("Dashboard: 策略统计失败", exc_info=True)

    # ── 模拟交易统计 ──
    try:
        accounts = list_paper_accounts(user_id)
        total_positions = sum(a.get("position_count", 0) or 0 for a in accounts)
        total_pnl = sum(a.get("total_pnl", 0.0) or 0.0 for a in accounts)
        overview["paper_trading"] = {
            "total_accounts": len(accounts),
            "total_positions": total_positions,
            "total_pnl": round(total_pnl, 2),
        }
    except Exception:
        logger.exception("Unexpected error in query_handlers")

        logger.warning("Dashboard: 模拟交易统计失败", exc_info=True)

    # ── 回测统计 ──
    try:
        bt_svc = get_backtest_service()
        bt_result = bt_svc.get_backtest_history(limit=10)
        bt_data_raw = bt_result.get("data", []) if isinstance(bt_result, dict) else []
        # bt_data_raw is a dict like {"list": [...], "total": N, ...} from get_history()
        if isinstance(bt_data_raw, dict):
            bt_list = bt_data_raw.get("list", [])
        elif isinstance(bt_data_raw, list):
            bt_list = bt_data_raw
        else:
            bt_list = []
        overview["backtest"] = {
            "total_runs": len(bt_list),
            "recent": _summarize_backtests(bt_list[:5]),
        }
    except Exception:
        logger.exception("Unexpected error in query_handlers")

        logger.warning("Dashboard: 回测统计失败", exc_info=True)

    # ── 通知统计 ──
    try:
        notif_svc = NotificationService()
        notif_result = await notif_svc.list_configs(user_id)
        configs = notif_result.get("data", []) if isinstance(notif_result, dict) else []
        overview["notifications"] = {
            "total_configs": len(configs),
            "recent_signals": [],  # 信号日志需额外查询
        }
    except Exception:
        logger.exception("Unexpected error in query_handlers")

        logger.warning("Dashboard: 通知统计失败", exc_info=True)

    return overview


def _count_by_status(strategies: list[dict]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for s in strategies:
        status = str(s.get("status", "unknown"))
        counts[status] = counts.get(status, 0) + 1
    return counts


def _summarize_backtests(records: list[dict]) -> list[dict]:
    return [
        {
            "id": r.get("id"),
            "strategy_name": r.get("strategy_name", ""),
            "stock_code": r.get("stock_code", ""),
            "sharpe_ratio": r.get("sharpe_ratio"),
            "total_return": r.get("total_return"),
            "max_drawdown": r.get("max_drawdown"),
            "created_at": r.get("created_at"),
        }
        for r in records
    ]
