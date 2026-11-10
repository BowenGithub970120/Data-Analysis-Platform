"""A5 同 ID 复查 · 后端契约行为锁。

覆盖 V0.1 AC-A2 的 HTTP 读侧：
- GET /api/performance/summary 按 backtest_id 返回同一条记录
- POST /api/performance/compare 支持单 ID，并回吐 missing
- GET /api/backtrader/history 不再因 snake_case response_model 与
  camelCase 数据错配而 500（D2a）
- 两次独立读取结果一致（刷新不丢）

本文件全部为 handler 级 mock 测试，**不连接数据库、不写任何表**，
因此不依赖生产库的真实记录；真实数据的端到端复查由
`ART-backups-2026-11-09/a5-endtoend/a5_api_probe.py` 在整库一致副本上完成。
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.src.apps.backtest.api.backtrader_router import (
    HistoryListResponse,
)
from backend.src.apps.backtest.api.backtrader_router import (
    router as backtrader_router,
)
from backend.src.apps.backtest.infrastructure.backtest_service import get_backtest_service
from backend.src.apps.performance.api.performance_router import router as performance_router
from backend.src.shared.core.auth import get_current_user

RECORD_ID = "bt_a4_real_20261109230647_000001sz"

# 与 BacktestHistory.to_frontend_dict() 完全一致的 camelCase 结构
_RECORD = {
    "id": RECORD_ID,
    "strategyId": "002_dual_ma",
    "strategyName": "双均线交叉策略",
    "strategyType": "002_dual_ma",
    "assetType": "stock",
    "stockCode": "000001.SZ",
    "stockName": "平安银行",
    "startDate": "2023-01-03",
    "endDate": "2025-12-31",
    "totalReturn": -0.05764523459999997,
    "annualReturn": -0.020940445853218637,
    "sharpeRatio": -0.26312610479962245,
    "maxDrawdown": 0.2496725523999997,
    "winRate": 0.3181818181818182,
    "profitLossRatio": 1.9353815944633266,
    "calmarRatio": 0.0,
    "equityCurve": [100000.0, 96486.78, 95269.66],
    "timestamps": ["2023-02-07", "2023-02-08", "2023-02-09"],
    "trades": [{"date": "2023-03-06", "side": "buy", "price": 11.84}],
    "createdAt": "2026-11-09 23:36:02",
}


def _fake_lookup(ids: list[str]) -> dict:
    """按请求 id 返回命中记录，其余进 missing。"""
    matched = [_RECORD for i in ids if i == RECORD_ID]
    return {
        "list": matched,
        "total": len(matched),
        "missing": [i for i in ids if i != RECORD_ID],
    }


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(performance_router)
    app.include_router(backtrader_router)
    # 后端测试标准做法：只覆盖鉴权依赖，不创建任何 Supabase session / JWT
    app.dependency_overrides[get_current_user] = lambda: {"id": "a5-contract-test"}
    service = MagicMock()
    service.get_backtest_history.return_value = {
        "data": {"list": [_RECORD], "total": 1, "limit": 200, "offset": 0},
        "error": None,
        "message": "success",
    }
    app.dependency_overrides[get_backtest_service] = lambda: service
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


# ── AC-A2 · 按同一 ID 读取 ──────────────────────────────────────────────────


def test_summary_returns_same_record_by_id(client):
    with patch("backend.src.db.backtest_history.get_history_by_ids", side_effect=_fake_lookup):
        resp = client.get("/api/performance/summary", params={"backtest_id": RECORD_ID})
    assert resp.status_code == 200
    body = resp.json()
    assert body["id"] == RECORD_ID
    assert body["total_return"] == _RECORD["totalReturn"]
    assert body["sharpe_ratio"] == _RECORD["sharpeRatio"]
    assert body["total_trades"] == 1
    assert body["equity_curve"] == _RECORD["equityCurve"]


def test_compare_accepts_single_id_and_reports_missing(client):
    with patch("backend.src.db.backtest_history.get_history_by_ids", side_effect=_fake_lookup):
        resp = client.post(
            "/api/performance/compare",
            json={"backtest_ids": [RECORD_ID, "NOT_EXIST"]},
        )
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["data"]) == 1
    assert body["data"][0]["id"] == RECORD_ID
    assert body["data"][0]["metrics"]["total_trades"] == 1
    assert body["missing"] == ["NOT_EXIST"]


def test_summary_twice_is_identical(client):
    """AC-A2「刷新不丢」：两次独立读取返回完全一致。"""
    with patch("backend.src.db.backtest_history.get_history_by_ids", side_effect=_fake_lookup):
        first = client.get("/api/performance/summary", params={"backtest_id": RECORD_ID})
        second = client.get("/api/performance/summary", params={"backtest_id": RECORD_ID})
    assert first.status_code == second.status_code == 200
    assert first.json() == second.json()


def test_summary_unknown_id_returns_404(client):
    with patch("backend.src.db.backtest_history.get_history_by_ids", side_effect=_fake_lookup):
        resp = client.get("/api/performance/summary", params={"backtest_id": "UNKNOWN"})
    assert resp.status_code == 404


# ── D2a · /history response_model 与 camelCase 数据对齐 ─────────────────────


def test_history_response_model_keeps_camel_case_fields():
    """修复前会抛 3 个 ValidationError(strategy_id / symbol / created_at)。"""
    response = HistoryListResponse(data=[_RECORD], total=1, page=1, page_size=200)
    dumped = response.model_dump()["data"][0]
    assert dumped["id"] == RECORD_ID
    assert dumped["strategyName"] == "双均线交叉策略"
    assert dumped["stockCode"] == "000001.SZ"
    assert dumped["totalReturn"] == _RECORD["totalReturn"]
    assert dumped["createdAt"] == "2026-11-09 23:36:02"


def test_history_endpoint_returns_200_with_full_record(client):
    """修复前该端点恒 500，导致绩效页选择器永远拿不到记录。"""
    resp = client.get("/api/backtrader/history", params={"limit": 200})
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1
    row = body["data"][0]
    assert row["id"] == RECORD_ID
    assert row["strategyName"] == "双均线交叉策略"
    assert row["totalReturn"] == _RECORD["totalReturn"]
