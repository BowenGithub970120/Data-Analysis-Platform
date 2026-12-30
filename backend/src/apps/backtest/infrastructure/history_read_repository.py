"""backtest_history 只读适配器 —— ADR-057 D1 Step 2「切读」的实现。

背景（2026-12-31 实测）
----------------------
* ``quant_backtests``（DDD 轨，22 列）：**0 行** —— A6 已按 ADR-052 清成归档空表，
  且 D3 已把 4 个写端点封成 410。
* ``backtest_history``（结果快照，29 列）：**2 行**，是真正的回测结果（生产活路径
  ``POST /api/backtrader/run`` 的落点）。

→ 读侧若继续读 DDD 轨，仪表盘「回测总数 / 最近回测」恒为 0（已登记缺陷 ``D-A6-01``）。
本模块把读源切到快照，DDD 仓储退化为**只读适配器**（写路径保持 410）。

三个映射决策（2026-12-31 owner 批准）
--------------------------------------
* **R-01 status 无映射目标** → 选「**读侧显式标注降级**」：快照行是**已完成回测的结果**，
  故映射为 ``BacktestStatus.COMPLETED``；快照没有 PENDING/RUNNING 语义，
  按状态过滤时只有 COMPLETED 命中，其余状态返回空（不伪造在途任务）。
* **R-02 主键模型冲突**（快照 VARCHAR ``bt_...`` ↔ DDD INTEGER 自增）→ 选「**业务键派生**」：
  读侧按 ``created_at`` 升序给每行分配稳定的 1..N 序号作为 int id。
  新行只会追加到末尾 → 既有序号稳定（唯一例外：删除会整体前移，见 ``README`` 注释）。
* **R-03 修剪策略差异**（``save_history`` 硬编码保留 500 条）→ 改为可配置（见 ``db/backtest_history.py``），
  读侧因此最多可见 500 行；本模块的分页/序号都在这 500 行窗口内计算。

已知降级（切读的代价，必须显式记账）
------------------------------------
1. ``strategy_id`` 过滤**失效**：快照的 ``strategy_id`` 是策略编码字符串（如 ``002_dual_ma``），
   DDD 侧是 DB 自增 int → 两者不可比 → 传入的 int 过滤条件被忽略（返回全部）。
2. ``name`` 用快照的 ``strategyName``；``strategy_id`` 映射为 0（与既有 ``_to_entity`` 口径一致：
   非数字策略 ID 一律归 0）。
3. 数值口径：快照存**小数绝对值**（如 ``total_return=-0.0576``），
   与 DDD ``entities`` 对 ``>1`` 指标按 ``/100`` 归一的口径**不同**（ADR-057 R-06）。
   本适配器**直用快照口径**（与 performance 页、生产活路径一致），不做换算。
4. ``initial_capital`` / ``final_value`` 由 ``equityCurve`` 首/末值派生；
   ``max_drawdown_duration`` 无来源 → 0；``commission`` 沿用领域默认值。
"""

from __future__ import annotations

import json
from datetime import date, datetime
from typing import Any

from ..domain.entities import Backtest, BacktestStatus
from ..domain.repositories import BacktestRepository

#: 快照里能被映射为「在途」状态的语义不存在 → 只有 COMPLETED
_MAPPED_STATUS = BacktestStatus.COMPLETED


def _safe_json(value: Any, default: Any = None) -> Any:
    if not value:
        return default
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value)
    except (json.JSONDecodeError, TypeError, ValueError):
        return default


def _to_date(value: Any) -> date:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    text = str(value or "").strip()
    for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%Y/%m/%d"):
        try:
            return datetime.strptime(text[: len(fmt) + 2], fmt).date()
        except ValueError:
            continue
    return date.today()


def _to_datetime(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value
    text = str(value or "").strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(text[: len(fmt) + 2], fmt)
        except ValueError:
            continue
    return datetime.now()


def _to_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def record_to_entity(record: dict[str, Any], sequence_id: int) -> Backtest:
    """快照记录（to_frontend_dict 结构）→ domain 实体。

    ``sequence_id`` 是 R-02 决策下的稳定序号（created_at 升序 1..N）。
    """
    equity = _safe_json(record.get("equityCurve"), []) or []
    trades = _safe_json(record.get("trades"), []) or []
    summary = _safe_json(record.get("summary"), {}) or {}

    initial_capital = _to_float(equity[0]) if equity else _to_float(summary.get("initial_capital"))
    final_value = _to_float(equity[-1]) if equity else _to_float(summary.get("final_value"))

    created_at = _to_datetime(record.get("createdAt"))
    return Backtest(
        id=sequence_id,
        # 快照的 strategy_id 是策略编码字符串，与 DDD 的 int 主键不可比 → 归 0（与既有映射一致）
        strategy_id=0,
        name=str(record.get("strategyName") or ""),
        start_date=_to_date(record.get("startDate")),
        end_date=_to_date(record.get("endDate")),
        initial_capital=initial_capital,
        status=_MAPPED_STATUS,
        created_at=created_at,
        completed_at=created_at,
        result=summary or None,
        final_value=final_value,
        total_return=_to_float(record.get("totalReturn")),
        annual_return=_to_float(record.get("annualReturn")),
        sharpe_ratio=_to_float(record.get("sharpeRatio")),
        max_drawdown=_to_float(record.get("maxDrawdown")),
        max_drawdown_duration=0,
        win_rate=_to_float(record.get("winRate")),
        profit_loss_ratio=_to_float(record.get("profitLossRatio")),
        total_trades=len(trades),
    )


class HistoryBacktestReadRepository(BacktestRepository):
    """从 ``backtest_history`` 读取回测的**只读**适配器（ADR-057 D1 Step 2）。

    写方法（save / delete / update_status）一律抛 ``NotImplementedError``：
    写路径已按 D3 封成 410，仓储不再具备写能力，避免"两处真相源"复活。
    """

    def __init__(self, limit: int = 500) -> None:
        self._limit = limit

    # ── 内部：读取快照行并分配稳定序号 ─────────────────────────────────────────
    def _rows(self) -> list[dict[str, Any]]:
        from backend.src.db.backtest_history import get_history

        payload = get_history(limit=self._limit, offset=0)
        rows = list(payload.get("list") or [])
        # get_history 按 created_at DESC 返回 → 反转为升序，让序号随新行追加而稳定
        rows.reverse()
        return rows

    def _entities(self) -> list[Backtest]:
        return [record_to_entity(row, idx) for idx, row in enumerate(self._rows(), start=1)]

    # ── 只读协议实现 ──────────────────────────────────────────────────────────
    def get_by_id(self, backtest_id: int) -> Backtest | None:
        for entity in self._entities():
            if entity.id == backtest_id:
                return entity
        return None

    def list(
        self,
        page: int = 1,
        page_size: int = 20,
        strategy_id: int | None = None,
        status: BacktestStatus | None = None,
    ) -> tuple[list[Backtest], int]:
        entities = self._entities()
        # status：快照只有「已完成」语义 → 非 COMPLETED 一律空结果（不伪造在途任务）
        if status is not None and status != _MAPPED_STATUS:
            return [], 0
        # strategy_id：快照侧是策略编码字符串，与 int 主键不可比 → 过滤条件不可用（忽略）
        total = len(entities)
        start = max(page - 1, 0) * page_size
        items = entities[start : start + page_size]
        return items, total

    # ── 写能力已被 D3 移除 ────────────────────────────────────────────────────
    def save(self, backtest: Backtest) -> Backtest:
        raise NotImplementedError("ADR-057 D1：回测写入已收敛到 backtest_history，此仓储只读")

    def delete(self, backtest_id: int) -> bool:
        raise NotImplementedError("ADR-057 D1：回测写入已收敛到 backtest_history，此仓储只读")

    def update_status(self, backtest_id: int, status: BacktestStatus) -> bool:
        raise NotImplementedError("ADR-057 D1：回测写入已收敛到 backtest_history，此仓储只读")
