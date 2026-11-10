"""D-A4-01 / D-A4-02 行为锁：回测历史明细保真 + 模拟数据源显式标注。

D-A4-01: _json_list 曾把日期字符串与交易 dict 全部降级为 0.0。
D-A4-02: 普通单标的路径静默降级随机 mock，meta.data_source 却仍声称 akshare。
本文件全部为纯函数/对象映射测试，不连接数据库、不写任何表。
"""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pandas as pd

from backend.src.apps.backtest.infrastructure import backtest_data_feeds as btf
from backend.src.apps.backtrader_engine import data_feeds
from backend.src.db.backtest_history import _dict_to_orm
from backend.src.shared.schemas.backtest import BacktestRequest

# ── D-A4-01 ────────────────────────────────────────────────────────────────


def test_json_list_preserves_timestamps_and_trade_details():
    """日期与交易明细必须原样落库，不能被 history_to_number 拍成 0.0。"""
    timestamps = ["2023-01-03", "2023-01-04", "2023-01-05"]
    trades = [
        {
            "date": "2023-03-06",
            "side": "buy",
            "price": 11.84,
            "volume": 7607,
            "pnl_rate": -10.98,
            "holding_days": 4,
        },
        {"date": "2023-03-10", "side": "sell", "price": 10.54, "pnl_rate": -10.98},
    ]
    obj = _dict_to_orm(
        {
            "id": "test_d_a4_01",
            "strategyName": "双均线交叉策略",
            "strategyType": "002_dual_ma",
            "assetType": "stock",
            "stockCode": "000001.SZ",
            "stockName": "平安银行",
            "startDate": "2023-01-03",
            "endDate": "2025-12-31",
            "timestamps": timestamps,
            "trades": trades,
            "returns": [0.0, 0.01, -0.02],
            "equityCurve": [100000.0, 101000.0, 98980.0],
            "summary": {"total_return": -0.0102, "total_trades": 2},
        }
    )

    assert json.loads(obj.timestamps_json) == timestamps
    assert json.loads(obj.trades_json) == trades
    assert json.loads(obj.returns_json) == [0.0, 0.01, -0.02]
    assert json.loads(obj.equity_curve_json) == [100000.0, 101000.0, 98980.0]
    assert json.loads(obj.summary_json)["total_trades"] == 2


def test_json_list_still_normalizes_numeric_strings():
    """数值列的历史归一行为不能因修复而退化。"""
    obj = _dict_to_orm({"returns": ["1.5", "2,000", "-0.5%"]})
    assert json.loads(obj.returns_json) == [1.5, 2000.0, -0.5]


# ── D-A4-02 ────────────────────────────────────────────────────────────────


def _sample_ohlcv(mock: bool) -> pd.DataFrame:
    df = pd.DataFrame(
        {
            "datetime": pd.to_datetime(["2024-01-02", "2024-01-03", "2024-01-04"]),
            "open": [10.0, 10.2, 10.1],
            "high": [10.5, 10.6, 10.4],
            "low": [9.8, 10.0, 9.9],
            "close": [10.2, 10.1, 10.3],
            "volume": [100000, 120000, 110000],
        }
    )
    if mock:
        df.attrs["art_is_mock_data"] = True
    return df


def test_create_data_feed_propagates_mock_marker():
    """降级产生的 feed 必须带 mock 标记。"""
    with patch.object(data_feeds, "_fetch_kline_data", return_value=_sample_ohlcv(True)):
        feed = data_feeds.create_data_feed("000001.SZ", start_date="2024-01-01", end_date="2024-12-31")
    assert feed is not None
    assert data_feeds.is_mock_data_feed(feed) is True


def test_create_data_feed_does_not_mark_real_data():
    """真实数据不得被误标成 mock。"""
    with patch.object(data_feeds, "_fetch_kline_data", return_value=_sample_ohlcv(False)):
        feed = data_feeds.create_data_feed("000001.SZ", start_date="2024-01-01", end_date="2024-12-31")
    assert feed is not None
    assert data_feeds.is_mock_data_feed(feed) is False


def _request() -> BacktestRequest:
    return BacktestRequest(
        symbol="000001.SZ",
        strategy="002_dual_ma",
        start_date="2024-01-01",
        end_date="2024-12-31",
        data_source="akshare",
    )


_CONTRACT = {
    "requires_special_data": False,
    "required_columns": ["open", "high", "low", "close", "volume"],
    "profile_id": "ohlcv",
    "supports_real_data": True,
    "description": "",
}


def test_build_strategy_feeds_labels_silent_mock_fallback():
    """单标的静默降级时，request.data_source 必须如实变成 mock。"""
    req = _request()
    feed = MagicMock()
    feed.art_is_mock_data = True
    with (
        patch.object(btf, "_resolve_strategy_data_contract", return_value=_CONTRACT),
        patch("backend.src.apps.backtrader_engine.create_data_feed", return_value=feed),
    ):
        btf.build_strategy_feeds(req)
    assert req.data_source == "mock"


def test_build_strategy_feeds_keeps_real_source_label():
    """真实数据源不得被误标，csv 路径同样不受影响。"""
    req = _request()
    feed = MagicMock()
    feed.art_is_mock_data = False
    with (
        patch.object(btf, "_resolve_strategy_data_contract", return_value=_CONTRACT),
        patch("backend.src.apps.backtrader_engine.create_data_feed", return_value=feed),
    ):
        btf.build_strategy_feeds(req)
    assert req.data_source == "akshare"
