"""指标快照仓储 — SQLite 实现（独立库 data/app/quant_metrics.db）。

* schema 由 migrations/app/quant_metrics/0001_init.sql 独占定义（ADR-036），此处不建表；
* 库路径取自 settings.DB_PATH_QUANT_METRICS（集中注册处），不自行用 __file__ 推算（ADR-033）；
* 事务边界由 with 上下文管理器保证（ADR-037），不在业务代码里散落 commit；
* 只依赖 domain 层实体/接口，不反向依赖 application / api（DDD 分层）。
"""

from __future__ import annotations

import logging
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from backend.src.shared.core.config import settings

from ..domain.metric_snapshot import METRIC_VERSION, MetricSnapshot

logger = logging.getLogger(__name__)

#: 允许参与分位统计的指标列白名单。列名虽然来自代码，仍显式收口，
#: 避免拼接 SQL 时把任意字符串当列名（注入防线）。
QUANTILE_METRIC_COLUMNS = frozenset(
    {
        "total_return",
        "annual_return",
        "max_drawdown",
        "sharpe_ratio",
        "sortino_ratio",
        "calmar_ratio",
        "volatility",
        "alpha",
        "beta",
        "info_ratio",
        "win_rate",
        "profit_loss_ratio",
        "relative_return",
        "var95",
        "cvar95",
        "trade_count",
    }
)

_TABLE = "quant_metric_snapshots"

_INSERT_COLUMNS = (
    "snapshot_id",
    "backtest_id",
    "strategy_id",
    "strategy_name",
    "strategy_type",
    "asset_type",
    "stock_code",
    "stock_name",
    "start_date",
    "end_date",
    "total_return",
    "annual_return",
    "max_drawdown",
    "sharpe_ratio",
    "sortino_ratio",
    "calmar_ratio",
    "volatility",
    "alpha",
    "beta",
    "info_ratio",
    "win_rate",
    "profit_loss_ratio",
    "relative_return",
    "var95",
    "cvar95",
    "trade_count",
    "metric_version",
    "created_at",
)


class SqliteMetricSnapshotRepository:
    """quant_metrics.db 的指标快照读写。"""

    def __init__(self, db_path: Path | None = None) -> None:
        self._db_path = db_path or settings.DB_PATH_QUANT_METRICS

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def save(self, snapshot: MetricSnapshot) -> None:
        """写入快照；同一 backtest_id 重跑时覆盖，避免历史分位被同一次回测重复计数。"""
        columns = ", ".join(_INSERT_COLUMNS)
        placeholders = ", ".join("?" for _ in _INSERT_COLUMNS)
        values = tuple(getattr(snapshot, column) for column in _INSERT_COLUMNS)
        with self._connect() as conn:
            conn.execute(
                f"INSERT OR REPLACE INTO {_TABLE} ({columns}) VALUES ({placeholders})",
                values,
            )

    def percentile_rank(
        self,
        *,
        metric: str,
        value: float,
        strategy_id: str | None = None,
    ) -> float | None:
        """返回 value 在样本中的分位（0~1），无样本返回 None。"""
        if metric not in QUANTILE_METRIC_COLUMNS:
            raise ValueError(f"不支持分位统计的指标列: {metric}")
        sql = f"SELECT COUNT(*) AS total, SUM(CASE WHEN {metric} <= ? THEN 1 ELSE 0 END) AS hits FROM {_TABLE}"
        params: list[Any] = [value]
        if strategy_id:
            sql += " WHERE strategy_id = ?"
            params.append(strategy_id)
        with self._connect() as conn:
            row = conn.execute(sql, params).fetchone()
        total = int(row["total"] or 0) if row is not None else 0
        if total <= 0:
            return None
        return int(row["hits"] or 0) / total


def _to_float(raw: Any) -> float:
    """宽松转 float（历史记录的指标可能来自 JSON，缺失视为 0）。"""
    if raw is None:
        return 0.0
    if isinstance(raw, int | float):
        return float(raw)
    try:
        return float(str(raw).replace("%", "").replace(",", "").strip())
    except (TypeError, ValueError):
        return 0.0


def snapshot_from_history_record(record: dict[str, Any]) -> MetricSnapshot:
    """把 POST /api/backtrader/history 的记录转成标量指标快照。

    指标优先取记录顶层（前端 camelCase 口径）；sortino / info_ratio / VaR 这类
    只在 summary 里出现的指标读后端 snake_case 口径。
    """
    summary = record.get("summary") or {}
    if not isinstance(summary, dict):
        summary = {}

    def pick(*keys: str) -> float:
        for key in keys:
            if record.get(key) is not None:
                return _to_float(record.get(key))
            if summary.get(key) is not None:
                return _to_float(summary.get(key))
        return 0.0

    trades = record.get("trades") or []
    backtest_id = str(record.get("id") or "").strip()
    return MetricSnapshot(
        snapshot_id=f"ms_{uuid.uuid4().hex}",
        backtest_id=backtest_id,
        strategy_id=str(record.get("strategyId") or record.get("strategy_id") or ""),
        strategy_name=str(record.get("strategyName") or record.get("strategy_name") or ""),
        strategy_type=str(record.get("strategyType") or record.get("strategy_type") or ""),
        asset_type=str(record.get("assetType") or record.get("asset_type") or "stock"),
        stock_code=str(record.get("stockCode") or record.get("stock_code") or ""),
        stock_name=str(record.get("stockName") or record.get("stock_name") or ""),
        start_date=str(record.get("startDate") or record.get("start_date") or ""),
        end_date=str(record.get("endDate") or record.get("end_date") or ""),
        total_return=pick("totalReturn", "total_return"),
        annual_return=pick("annualReturn", "annual_return"),
        max_drawdown=pick("maxDrawdown", "max_drawdown"),
        sharpe_ratio=pick("sharpeRatio", "sharpe_ratio"),
        sortino_ratio=pick("sortinoRatio", "sortino_ratio"),
        calmar_ratio=pick("calmarRatio", "calmar_ratio"),
        volatility=pick("volatility"),
        alpha=pick("alpha"),
        beta=pick("beta"),
        info_ratio=pick("infoRatio", "info_ratio"),
        win_rate=pick("winRate", "win_rate"),
        profit_loss_ratio=pick("profitLossRatio", "profit_loss_ratio"),
        relative_return=pick("relativeReturn", "relative_return"),
        var95=pick("var95", "var_95"),
        cvar95=pick("cvar95", "cvar_95"),
        trade_count=len(trades) if isinstance(trades, list) else 0,
        metric_version=METRIC_VERSION,
        created_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    )
