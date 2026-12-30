"""ADR-057 D1 Step 2「切读」契约锁（2026-12-31）。

这些用例锁住切读后的**读侧语义**，防止后续改动把「读源唯一 = backtest_history」
或三个映射决策悄悄改回去：

* 读源唯一：查询只来自 ``backtest_history`` 快照（DDD 轨 ``quant_backtests`` 已归档为空表）。
* R-01 status 降级：快照行映射为 ``COMPLETED``；按非 COMPLETED 过滤返回空。
* R-02 主键派生：int id 按 ``created_at`` 升序稳定分配，新行追加不影响既有序号。
* R-03 修剪可配置：``save_history`` 的保留条数可由 ``ART_BACKTEST_HISTORY_KEEP`` 覆盖。
* 写能力已移除：仓储的 save / delete / update_status 一律抛 ``NotImplementedError``。
"""

from __future__ import annotations

import pytest

from backend.src.apps.backtest.domain.entities import BacktestStatus
from backend.src.apps.backtest.infrastructure.history_read_repository import (
    HistoryBacktestReadRepository,
    record_to_entity,
)


def _row(
    rid: str = "bt_a_001",
    name: str = "双均线交叉策略",
    created: str = "2026-01-02 03:04:05",
    total_return: float = -0.0576,
    equity: list[float] | None = None,
    trades: list[dict] | None = None,
) -> dict:
    return {
        "id": rid,
        "strategyId": "002_dual_ma",
        "strategyName": name,
        "startDate": "2023-01-03",
        "endDate": "2025-12-31",
        "totalReturn": total_return,
        "annualReturn": -0.0209,
        "maxDrawdown": 0.2497,
        "sharpeRatio": -0.2631,
        "winRate": 0.3182,
        "profitLossRatio": 1.9354,
        "equityCurve": equity if equity is not None else [100000.0, 94235.48],
        "trades": trades if trades is not None else [{"date": "2023-03-06"}, {"date": "2023-04-06"}],
        "summary": {"total_return": total_return},
        "createdAt": created,
    }


@pytest.fixture
def fake_history(monkeypatch):
    """把 backtest_history.get_history 换成内存实现（不碰真库）。"""
    rows: list[dict] = []

    def _get_history(strategy_id=None, stock_code=None, limit=200, offset=0):  # noqa: ARG001
        ordered = list(reversed(rows))  # 真实现按 created_at DESC 返回
        return {"list": ordered[offset : offset + limit], "total": len(ordered)}

    import backend.src.db.backtest_history as hist

    monkeypatch.setattr(hist, "get_history", _get_history)
    return rows


# ── 读源与映射 ───────────────────────────────────────────────────────────────


def test_list_reads_from_snapshot(fake_history):
    fake_history.extend([_row(rid="bt_b_002", created="2026-02-02 00:00:00"), _row(rid="bt_a_001")])

    items, total = HistoryBacktestReadRepository().list(page=1, page_size=10)

    assert total == 2
    assert len(items) == 2
    # 序号按 created_at 升序：bt_a_001 更早 → id=1
    assert [b.id for b in items] == [1, 2]
    assert items[0].name == "双均线交叉策略"


def test_entity_mapping_uses_snapshot_values(fake_history):
    fake_history.append(_row(total_return=-0.1234))

    items, _ = HistoryBacktestReadRepository().list()
    entity = items[0]

    assert entity.status is BacktestStatus.COMPLETED  # R-01：降级为已完成
    assert entity.total_return == pytest.approx(-0.1234)  # 快照口径直用，不做 /100 换算
    assert entity.final_value == pytest.approx(94235.48)  # 由 equityCurve 末值派生
    assert entity.initial_capital == pytest.approx(100000.0)  # 由 equityCurve 首值派生
    assert entity.total_trades == 2  # 由 trades 长度派生
    assert entity.strategy_id == 0  # 快照 strategy_id 是编码字符串 → 与 int 主键不可比
    assert entity.max_drawdown_duration == 0  # 快照无来源


def test_sequence_ids_stable_when_new_row_appends(fake_history):
    fake_history.append(_row(rid="bt_a_001", created="2026-01-02 03:04:05"))
    repo = HistoryBacktestReadRepository()
    before = [b.id for b in repo.list()[0]]

    fake_history.append(_row(rid="bt_c_003", created="2026-03-03 03:03:03"))
    after = [b.id for b in repo.list()[0]]

    assert after[: len(before)] == before  # 既有序号不受新行影响
    assert after[-1] == len(after)  # 新行拿到新序号


# ── 过滤语义（降级必须显式） ────────────────────────────────────────────────


def test_status_filter_only_completed_matches(fake_history):
    fake_history.append(_row())
    repo = HistoryBacktestReadRepository()

    assert repo.list(status=BacktestStatus.COMPLETED)[1] == 1
    # 快照没有「在途」语义 → 不得伪造
    assert repo.list(status=BacktestStatus.PENDING)[1] == 0
    assert repo.list(status=BacktestStatus.RUNNING)[1] == 0


def test_strategy_id_filter_is_not_comparable_and_ignored(fake_history):
    fake_history.append(_row())
    repo = HistoryBacktestReadRepository()

    items, total = repo.list(strategy_id=123)

    assert total == 1  # 过滤条件不可用 → 不过滤（而非返回空造成"没有数据"假象）
    assert len(items) == 1


def test_get_by_id_returns_none_for_unknown(fake_history):
    fake_history.append(_row())

    repo = HistoryBacktestReadRepository()

    assert repo.get_by_id(1) is not None
    assert repo.get_by_id(99) is None


# ── 写能力已移除 ─────────────────────────────────────────────────────────────


@pytest.mark.parametrize("call", ["save", "delete", "update_status"])
def test_write_methods_are_blocked(fake_history, call):
    repo = HistoryBacktestReadRepository()

    with pytest.raises(NotImplementedError):
        if call == "save":
            repo.save(None)
        elif call == "delete":
            repo.delete(1)
        else:
            repo.update_status(1, BacktestStatus.COMPLETED)


# ── R-03 修剪可配置 ───────────────────────────────────────────────────────────


def test_history_keep_limit_is_configurable(monkeypatch):
    from backend.src.db.backtest_history import _history_keep_limit

    monkeypatch.delenv("ART_BACKTEST_HISTORY_KEEP", raising=False)
    assert _history_keep_limit() == 500

    monkeypatch.setenv("ART_BACKTEST_HISTORY_KEEP", "120")
    assert _history_keep_limit() == 120

    monkeypatch.setenv("ART_BACKTEST_HISTORY_KEEP", "abc")
    assert _history_keep_limit() == 500


# ── 映射函数的边界 ───────────────────────────────────────────────────────────


def test_record_to_entity_handles_missing_fields():
    entity = record_to_entity({}, 7)

    assert entity.id == 7
    assert entity.status is BacktestStatus.COMPLETED
    assert entity.total_return == 0.0
    assert entity.total_trades == 0
