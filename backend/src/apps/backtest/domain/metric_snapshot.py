"""回测指标快照 — 领域实体与仓储接口。

为什么单独一个库（data/app/quant_metrics.db）：

* unified.db::backtest_history 是**结果快照**，存收益曲线与交易明细，体积大且只保留
  最近 500 条；
* 「历史分位 / 同策略跨期对比」只需要**标量指标**，独立库可长期保留而不挤占主库；
* 依据 ADR-034 联邦原则：多库并存、单一目录，不做跨库 JOIN，也不并入其他库。

schema 由 db/migrations/app/quant_metrics/0001_init.sql 独占定义（ADR-036），
本模块只描述领域对象，不含任何 SQL。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

#: 指标口径版本。口径（百分比 vs 小数、年化基准）一旦调整必须升版本，
#: 历史样本才不会被静默混用。
METRIC_VERSION = "v1"


@dataclass(frozen=True)
class MetricSnapshot:
    """一次回测的标量指标横截面。"""

    snapshot_id: str
    backtest_id: str
    strategy_id: str = ""
    strategy_name: str = ""
    strategy_type: str = ""
    asset_type: str = "stock"
    stock_code: str = ""
    stock_name: str = ""
    start_date: str = ""
    end_date: str = ""
    total_return: float = 0.0
    annual_return: float = 0.0
    max_drawdown: float = 0.0
    sharpe_ratio: float = 0.0
    sortino_ratio: float = 0.0
    calmar_ratio: float = 0.0
    volatility: float = 0.0
    alpha: float = 0.0
    beta: float = 0.0
    info_ratio: float = 0.0
    win_rate: float = 0.0
    profit_loss_ratio: float = 0.0
    relative_return: float = 0.0
    var95: float = 0.0
    cvar95: float = 0.0
    trade_count: int = 0
    metric_version: str = METRIC_VERSION
    created_at: str = ""


class MetricSnapshotRepository(Protocol):
    """指标快照仓储（写入 + 横截面分位查询）。"""

    def save(self, snapshot: MetricSnapshot) -> None:
        """写入或按 backtest_id 覆盖一条快照。"""
        ...

    def percentile_rank(
        self,
        *,
        metric: str,
        value: float,
        strategy_id: str | None = None,
    ) -> float | None:
        """返回 value 在样本中的分位（0~1）；无样本时返回 None。"""
        ...
