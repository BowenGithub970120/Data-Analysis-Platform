"""仪表盘领域 —— 领域模型。

仪表盘为聚合查询边界，本身不拥有聚合根或写模型；其"领域"由展示契约构成：
- ``DashboardOverview`` 等聚合视图模型（对齐前端类型）
- 领域服务将 strategy / paper_trade / backtest / notification 各域汇总为统一视图。

实体保持纯数据模型（无数据库依赖），供 application 层编排与 api 层序列化复用。
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class StrategySummary:
    """策略的轻量展示摘要。"""

    id: str
    name: str
    status: str
    pnl: float | None = None


@dataclass(frozen=True)
class RecentAlert:
    """最近告警条目。"""

    id: str
    level: str
    message: str
    created_at: str
    status: str = "active"


@dataclass(frozen=True)
class SystemHealth:
    """后端系统健康指标。"""

    cpu_percent: float = 0.0
    memory_percent: float = 0.0
    disk_percent: float = 0.0
    backend_uptime_seconds: float = 0.0


@dataclass(frozen=True)
class StrategyStats:
    """策略状态计数。"""

    total: int = 0
    active: int = 0
    paused: int = 0
    draft: int = 0
    items: list[StrategySummary] = field(default_factory=list)


@dataclass(frozen=True)
class PaperTradingStats:
    """模拟交易统计。"""

    account_count: int = 0
    total_pnl: float = 0.0
    total_pnl_percent: float = 0.0
    active_accounts: int = 0


@dataclass(frozen=True)
class BacktestStats:
    """回测统计。"""

    total_runs: int = 0
    recent_runs: int = 0
    avg_sharpe: float = 0.0
    avg_win_rate: float = 0.0
    best_strategy: str = ""


@dataclass(frozen=True)
class DashboardOverview:
    """仪表盘聚合概览的领域视图模型。"""

    strategies: StrategyStats = field(default_factory=StrategyStats)
    paper_trading: PaperTradingStats = field(default_factory=PaperTradingStats)
    backtest: BacktestStats = field(default_factory=BacktestStats)
    recent_alerts: list[RecentAlert] = field(default_factory=list)
    system_health: SystemHealth = field(default_factory=SystemHealth)
