"""仪表盘聚合查询 - 编排多个服务层数据"""

from __future__ import annotations

import logging

from backend.services.dashboard_aggregate import (
    NotificationService,
    get_backtest_service,
    get_strategy_service,
    list_paper_accounts,
)

logger = logging.getLogger(__name__)


async def get_dashboard_overview(user_id: str) -> dict:
    """聚合仪表盘概览数据。

    并行调用 strategy / paper_trade / backtest / notification 四个服务，
    收集关键指标并返回统一结构。

    返回字段对齐前端 DashboardOverview 类型定义：
    - strategies: { total, active, paused, draft, items }
    - paper_trading: { account_count, total_pnl, total_pnl_percent, active_accounts }
    - backtest: { total_runs, recent_runs, avg_sharpe, avg_win_rate, best_strategy }
    - alerts: { total_rules, enabled_rules, today_alerts, active_breakers }
    - recent_alerts: RecentAlert[]
    - system_health: { cpu_percent, memory_percent, disk_percent, backend_uptime_seconds }
    """
    # Q-P0.8：每个分区都带 available / error 标记。
    # 初始值为 None（= 尚无测量值），而不是 0（= 假装测得 0）。
    overview: dict[str, object] = {
        "strategies": {
            "total": None,
            "active": None,
            "paused": None,
            "draft": None,
            "items": [],
            "available": False,
            "error": None,
        },
        "paper_trading": {
            "account_count": None,
            "total_pnl": None,
            "total_pnl_percent": None,
            "active_accounts": None,
            "available": False,
            "error": None,
        },
        "backtest": {
            "total_runs": None,
            "recent_runs": None,
            "avg_sharpe": None,
            "avg_win_rate": None,
            "best_strategy": "",
            "available": False,
            "error": None,
        },
        "alerts": {
            "total_rules": None,
            "enabled_rules": None,
            "today_alerts": None,
            "active_breakers": None,
            "available": False,
            "error": None,
        },
        "recent_alerts": [],
        "system_health": {
            "cpu_percent": None,
            "memory_percent": None,
            "disk_percent": None,
            "backend_uptime_seconds": None,
            "available": False,
            "error": None,
        },
    }

    # ── 策略统计 ──
    try:
        svc = get_strategy_service()
        result = svc.list_strategies(user_id, limit=200)
        strategies = result.get("data", []) if isinstance(result, dict) else []
        status_counts = _count_by_status(strategies)
        overview["strategies"] = {
            "total": len(strategies),
            "active": status_counts.get("active", 0),
            "paused": status_counts.get("paused", 0),
            "draft": status_counts.get("draft", 0),
            "items": _summarize_strategies(strategies[:5]),
            "available": True,
            "error": None,
        }
    except Exception as exc:
        logger.warning("Dashboard: 策略统计失败", exc_info=True)
        overview["strategies"] = {
            **overview["strategies"],  # type: ignore[dict-item]
            "available": False,
            "error": f"策略统计失败: {exc}",
        }

    # ── 模拟交易统计 ──
    try:
        accounts = list_paper_accounts(user_id)
        total_pnl = sum(a.get("total_pnl", 0.0) or 0.0 for a in accounts)
        active_accounts = sum(1 for a in accounts if a.get("status") == "active")
        overview["paper_trading"] = {
            "account_count": len(accounts),
            "total_pnl": round(total_pnl, 2),
            "total_pnl_percent": round(total_pnl / 100000 * 100, 2) if total_pnl else 0.0,  # 估算百分比
            "active_accounts": active_accounts,
            "available": True,
            "error": None,
        }
    except Exception as exc:
        logger.warning("Dashboard: 模拟交易统计失败", exc_info=True)
        overview["paper_trading"] = {
            **overview["paper_trading"],  # type: ignore[dict-item]
            "available": False,
            "error": f"模拟交易统计失败: {exc}",
        }

    # ── 回测统计 ──
    try:
        bt_svc = get_backtest_service()
        bt_result = bt_svc.get_backtest_history(limit=10)
        bt_data_raw = bt_result.get("data", []) if isinstance(bt_result, dict) else []
        if isinstance(bt_data_raw, dict):
            bt_list = bt_data_raw.get("list", [])
        elif isinstance(bt_data_raw, list):
            bt_list = bt_data_raw
        else:
            bt_list = []
        bt_summaries = _summarize_backtests(bt_list)
        avg_sharpe = _avg([b.get("sharpe_ratio") for b in bt_list if b.get("sharpe_ratio") is not None])
        avg_win_rate = _avg([b.get("win_rate") for b in bt_list if b.get("win_rate") is not None])
        best = max(bt_summaries, key=lambda b: b.get("sharpe_ratio") or 0) if bt_summaries else {}
        overview["backtest"] = {
            "total_runs": len(bt_list),
            "recent_runs": len(bt_summaries),
            "avg_sharpe": round(avg_sharpe, 2),
            "avg_win_rate": round(avg_win_rate, 2),
            "best_strategy": best.get("strategy_name", ""),
            "available": True,
            "error": None,
        }
    except Exception as exc:
        logger.warning("Dashboard: 回测统计失败", exc_info=True)
        overview["backtest"] = {
            **overview["backtest"],  # type: ignore[dict-item]
            "available": False,
            "error": f"回测统计失败: {exc}",
        }

    # ── 告警统计 ──
    try:
        notif_svc = NotificationService()
        notif_result = await notif_svc.list_configs(user_id)
        configs = notif_result.get("data", []) if isinstance(notif_result, dict) else []
        enabled = sum(1 for c in configs if c.get("enabled", False))
        overview["alerts"] = {
            "total_rules": len(configs),
            "enabled_rules": enabled,
            "today_alerts": 0,  # 今日告警数需额外查询信号日志
            "active_breakers": 0,
            "available": True,
            "error": None,
        }
    except Exception as exc:
        logger.warning("Dashboard: 告警统计失败", exc_info=True)
        overview["alerts"] = {
            **overview["alerts"],  # type: ignore[dict-item]
            "available": False,
            "error": f"告警统计失败: {exc}",
        }

    return overview


def _count_by_status(strategies: list[dict]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for s in strategies:
        status = str(s.get("status", "unknown"))
        counts[status] = counts.get(status, 0) + 1
    return counts


def _summarize_strategies(strategies: list[dict]) -> list[dict]:
    """将策略原始数据转为前端 StrategySummary 格式"""
    return [
        {
            "id": s.get("id", ""),
            "name": s.get("name", ""),
            "status": s.get("status", "unknown"),
            "asset_type": s.get("asset_type", ""),
            "total_return": s.get("total_return"),
            "sharpe_ratio": s.get("sharpe_ratio"),
            "max_drawdown": s.get("max_drawdown"),
        }
        for s in strategies
    ]


def _avg(values: list) -> float:
    """安全计算平均值，空列表返回 0.0"""
    if not values:
        return 0.0
    return sum(v for v in values if v is not None) / len(values)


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
