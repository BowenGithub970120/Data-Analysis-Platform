"""测试 market_data_adapter.py - 市场数据适配器服务层

覆盖 backend/services/market_data_adapter.py 的核心函数：
- _map_frequency_to_period
- _normalize_project_points, _collapse_points_by_frequency
- _build_exogenous_rows, _sanitize_exogenous_fields
- _validate_time_series_preview, _build_quant_source_snapshot
- _probe_xtquant_status, _normalize_kline_points
- _load_quant_series, _validate_sktime_points, _build_preview_payload
- _load_roujiaosuo_series, _load_beefo_series, _load_mooket_series
- preview_project_series, test_project_source
- get_project_series, get_market_series
"""

import os
import sys
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))


# ── 辅助函数测试 ─────────────────────────────────────────────────────────────


class TestMapFrequencyToPeriod:
    """测试 _map_frequency_to_period 函数"""

    def test_map_daily(self):
        """测试日频率映射"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _map_frequency_to_period

        assert _map_frequency_to_period("D") == "1d"
        assert _map_frequency_to_period("d") == "1d"

    def test_map_weekly(self):
        """测试周频率映射"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _map_frequency_to_period

        assert _map_frequency_to_period("W") == "1w"
        assert _map_frequency_to_period("w") == "1w"

    def test_map_monthly(self):
        """测试月频率映射"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _map_frequency_to_period

        assert _map_frequency_to_period("M") == "1mon"
        assert _map_frequency_to_period("m") == "1mon"

    def test_map_quarterly(self):
        """测试季度频率映射"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _map_frequency_to_period

        assert _map_frequency_to_period("Q") == "1q"

    def test_map_yearly(self):
        """测试年频率映射"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _map_frequency_to_period

        assert _map_frequency_to_period("Y") == "1y"

    def test_map_unknown_returns_default(self):
        """测试未知频率返回默认值"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _map_frequency_to_period

        assert _map_frequency_to_period("unknown") == "1d"
        assert _map_frequency_to_period("") == "1d"
        assert _map_frequency_to_period(None) == "1d"


class TestNormalizeProjectPoints:
    """测试 _normalize_project_points 函数"""

    def test_normalize_basic(self):
        """测试基本归一化"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _normalize_project_points

        points = [
            {"month": "2024-01", "total_import": 100.5},
            {"month": "2024-01", "total_import": 200.3},
            {"month": "2024-02", "total_import": 150.0},
        ]

        result = _normalize_project_points(points, "total_import")

        assert len(result) == 2
        assert any(p["timestamp"] == "2024-01" for p in result)
        assert any(p["timestamp"] == "2024-02" for p in result)

    def test_normalize_empty_input(self):
        """测试空输入"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _normalize_project_points

        result = _normalize_project_points([], "total_import")
        assert result == []

    def test_normalize_with_timestamp_field(self):
        """测试使用 timestamp 字段"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _normalize_project_points

        points = [
            {"timestamp": "2024-01-15", "price": 50.0},
            {"timestamp": "2024-01-20", "price": 55.0},
        ]

        result = _normalize_project_points(points, "price")

        assert len(result) == 2
        assert result[0]["value"] == 50.0

    def test_normalize_skips_invalid_values(self):
        """测试跳过无效值"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _normalize_project_points

        points = [
            {"month": "2024-01", "total_import": 100.0},
            {"month": "2024-01", "total_import": None},
            {"month": "", "total_import": 200.0},
            {"month": "2024-02", "total_import": "invalid"},
        ]

        result = _normalize_project_points(points, "total_import")
        assert len(result) == 1


class TestCollapsePointsByFrequency:
    """测试 _collapse_points_by_frequency 函数"""

    def test_collapse_monthly(self):
        """测试月度聚合"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _collapse_points_by_frequency

        points = [
            {"timestamp": "2024-01-01", "value": 100.0},
            {"timestamp": "2024-01-15", "value": 110.0},
            {"timestamp": "2024-02-01", "value": 120.0},
        ]

        result = _collapse_points_by_frequency(points, "M")

        assert len(result) == 2
        # 使用 'last' 聚合，所以取最后一个值的时间戳
        assert result[0]["timestamp"] == "2024-01-15"
        assert result[0]["value"] == 110.0

    def test_collapse_empty_input(self):
        """测试空输入"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _collapse_points_by_frequency

        result = _collapse_points_by_frequency([], "M")
        assert result == []

    def test_collapse_invalid_dataframe(self):
        """测试无效 DataFrame"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _collapse_points_by_frequency

        result = _collapse_points_by_frequency([{"no_timestamp": "x"}], "D")
        assert result == []


class TestBuildExogenousRows:
    """测试 _build_exogenous_rows 函数"""

    def test_build_basic(self):
        """测试基本构建"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _build_exogenous_rows

        points = [
            {"timestamp": "2024-01", "price": 100.0, "volume": 1000.0},
            {"timestamp": "2024-02", "price": 110.0, "volume": 1200.0},
        ]

        result = _build_exogenous_rows(points, "price", ["volume"])

        assert len(result) == 2
        assert "timestamp" in result[0]
        assert "volume" in result[0]
        assert "price" not in result[0]

    def test_build_skips_target_field(self):
        """测试跳过目标字段"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _build_exogenous_rows

        points = [
            {"timestamp": "2024-01", "price": 100.0, "volume": 1000.0},
        ]

        result = _build_exogenous_rows(points, "price", ["price"])

        assert len(result) == 0

    def test_build_empty_input(self):
        """测试空输入"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _build_exogenous_rows

        result = _build_exogenous_rows([], "price", ["volume"])
        assert result == []


class TestSanitizeExogenousFields:
    """测试 _sanitize_exogenous_fields 函数"""

    def test_sanitize_roujiaosuo(self):
        """测试肉交所字段清理"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _sanitize_exogenous_fields

        result = _sanitize_exogenous_fields(
            "market-data:roujiaosuo",
            "price",
            ["avg_price", "index_value", "invalid_field"],
        )

        assert "avg_price" in result
        assert "index_value" in result
        assert "invalid_field" not in result

    def test_sanitize_quant_akshare(self):
        """测试量化数据字段清理"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _sanitize_exogenous_fields

        result = _sanitize_exogenous_fields(
            "quant:akshare",
            "close",
            ["open", "high", "low", "volume", "invalid"],
        )

        assert "open" in result
        assert "high" in result
        assert "low" in result
        assert "volume" in result
        assert "invalid" not in result

    def test_sanitize_skips_target(self):
        """测试跳过目标字段"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _sanitize_exogenous_fields

        result = _sanitize_exogenous_fields(
            "market-data:roujiaosuo",
            "avg_price",
            ["avg_price"],
        )

        assert len(result) == 0

    def test_sanitize_empty(self):
        """测试空输入"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _sanitize_exogenous_fields

        result = _sanitize_exogenous_fields("quant:akshare", "close", [])
        assert result == []

        result = _sanitize_exogenous_fields("quant:akshare", "close", None)
        assert result == []


class TestValidateTimeSeriesPreview:
    """测试 _validate_time_series_preview 函数"""

    def test_validate_empty_input(self):
        """测试空输入"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _validate_time_series_preview

        result = _validate_time_series_preview([], "D")

        assert result["valid"] is False
        assert result["row_count"] == 0
        assert "blocking_warnings" in result
        assert len(result["blocking_warnings"]) > 0

    def test_validate_valid_input(self):
        """测试有效输入"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _validate_time_series_preview

        points = [
            {"timestamp": "2024-01-01", "value": 100.0},
            {"timestamp": "2024-01-02", "value": 101.0},
            {"timestamp": "2024-01-03", "value": 102.0},
            {"timestamp": "2024-01-04", "value": 103.0},
            {"timestamp": "2024-01-05", "value": 104.0},
            {"timestamp": "2024-01-06", "value": 105.0},
        ]

        result = _validate_time_series_preview(points, "D", min_rows=6)

        assert result["row_count"] == 6
        assert "start" in result
        assert "end" in result

    def test_validate_with_duplicates(self):
        """测试有重复时间点"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _validate_time_series_preview

        points = [
            {"timestamp": "2024-01-01", "value": 100.0},
            {"timestamp": "2024-01-01", "value": 101.0},
            {"timestamp": "2024-01-02", "value": 102.0},
            {"timestamp": "2024-01-03", "value": 103.0},
            {"timestamp": "2024-01-04", "value": 104.0},
            {"timestamp": "2024-01-05", "value": 105.0},
        ]

        result = _validate_time_series_preview(points, "D", min_rows=6)

        assert result["duplicate_count"] == 1
        # 检查警告包含重复信息的关键词
        assert any("重复" in w for w in result["warnings"])

    def test_validate_with_invalid_times(self):
        """测试有无效时间"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _validate_time_series_preview

        points = [
            {"timestamp": "invalid-date", "value": 100.0},
            {"timestamp": "2024-01-02", "value": 101.0},
            {"timestamp": "2024-01-03", "value": 102.0},
            {"timestamp": "2024-01-04", "value": 103.0},
            {"timestamp": "2024-01-05", "value": 104.0},
            {"timestamp": "2024-01-06", "value": 105.0},
        ]

        result = _validate_time_series_preview(points, "D", min_rows=6)

        assert result["invalid_time_count"] == 1

    def test_validate_with_invalid_values(self):
        """测试有无效数值"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _validate_time_series_preview

        points = [
            {"timestamp": "2024-01-01", "value": "invalid"},
            {"timestamp": "2024-01-02", "value": 101.0},
            {"timestamp": "2024-01-03", "value": 102.0},
            {"timestamp": "2024-01-04", "value": 103.0},
            {"timestamp": "2024-01-05", "value": 104.0},
            {"timestamp": "2024-01-06", "value": 105.0},
        ]

        result = _validate_time_series_preview(points, "D", min_rows=6)

        assert result["invalid_value_count"] == 1


class TestBuildQuantSourceSnapshot:
    """测试 _build_quant_source_snapshot 函数"""

    def test_build_connected(self):
        """测试连接状态"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _build_quant_source_snapshot

        result = _build_quant_source_snapshot(
            symbol="000001.SZ",
            provider="akshare",
            connected=True,
            message="连接成功",
        )

        assert result["symbol"] == "000001.SZ"
        assert result["connected"] is True
        assert result["status"] == "ready"
        assert result["provider"] == "akshare"

    def test_build_disconnected(self):
        """测试断开状态"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _build_quant_source_snapshot

        result = _build_quant_source_snapshot(
            symbol="000001.SZ",
            provider="akshare",
            connected=False,
            message="连接失败",
        )

        assert result["connected"] is False
        assert result["status"] == "disconnected"

    def test_build_with_warnings(self):
        """测试带警告信息"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _build_quant_source_snapshot

        result = _build_quant_source_snapshot(
            symbol="",
            provider="akshare",
            connected=False,
            message="测试",
            warnings=["警告1", "警告2"],
        )

        # 原始警告 + 自动添加的关于空标的的警告
        assert len(result["warnings"]) >= 2
        assert "警告1" in result["warnings"]
        assert "警告2" in result["warnings"]

    def test_build_empty_symbol(self):
        """测试空标的代码"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _build_quant_source_snapshot

        result = _build_quant_source_snapshot(
            symbol="",
            provider="akshare",
            connected=False,
            message="测试",
        )

        assert result["symbol"] == "UNKNOWN"


class TestNormalizeKlinePoints:
    """测试 _normalize_kline_points 函数"""

    def test_normalize_basic(self):
        """测试基本归一化"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _normalize_kline_points

        rows = [
            {"date": "2024-01-01", "open": 100.0, "high": 105.0, "low": 98.0, "close": 103.0, "volume": 1000000},
            {"date": "2024-01-02", "open": 103.0, "high": 108.0, "low": 102.0, "close": 106.0, "volume": 1200000},
        ]

        result = _normalize_kline_points(rows)

        assert len(result) == 2
        assert result[0]["timestamp"] == "2024-01-01"
        assert result[0]["open"] == 100.0
        assert result[0]["high"] == 105.0
        assert result[0]["close"] == 103.0
        assert result[0]["value"] == 103.0

    def test_normalize_with_timestamp(self):
        """测试使用 timestamp 字段"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _normalize_kline_points

        rows = [
            {"timestamp": "2024-01-01 10:00:00", "close": 100.0},
        ]

        result = _normalize_kline_points(rows)

        assert result[0]["timestamp"] == "2024-01-01"

    def test_normalize_skips_empty(self):
        """测试跳过空数据"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _normalize_kline_points

        rows = [
            {"date": "", "close": 100.0},
        ]

        result = _normalize_kline_points(rows)
        assert len(result) == 0

    def test_normalize_handles_invalid_numbers(self):
        """测试处理无效数字"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _normalize_kline_points

        rows = [
            {"date": "2024-01-01", "open": "invalid", "close": 100.0},
        ]

        result = _normalize_kline_points(rows)
        assert result[0]["open"] is None
        assert result[0]["close"] == 100.0


# ── 数据加载函数测试 ─────────────────────────────────────────────────────────


class TestValidateSktimePoints:
    """测试 _validate_sktime_points 函数"""

    def test_validate_success(self):
        """测试验证成功"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _validate_sktime_points

        points = [
            {"timestamp": "2024-01-01", "value": 100.0},
            {"timestamp": "2024-01-02", "value": 101.0},
            {"timestamp": "2024-01-03", "value": 102.0},
            {"timestamp": "2024-01-04", "value": 103.0},
            {"timestamp": "2024-01-05", "value": 104.0},
            {"timestamp": "2024-01-06", "value": 105.0},
        ]

        result = _validate_sktime_points(points, "D", min_rows=6)

        assert len(result) == 6

    def test_validate_insufficient_rows(self):
        """测试行数不足"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _validate_sktime_points

        points = [
            {"timestamp": "2024-01-01", "value": 100.0},
        ]

        with pytest.raises(ValueError, match="至少需要"):
            _validate_sktime_points(points, "D", min_rows=6)


class TestBuildPreviewPayload:
    """测试 _build_preview_payload 函数"""

    def test_build_success(self):
        """测试构建预览数据成功"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _build_preview_payload

        points = [
            {"timestamp": "2024-01-01", "value": 100.0},
            {"timestamp": "2024-01-02", "value": 101.0},
            {"timestamp": "2024-01-03", "value": 102.0},
            {"timestamp": "2024-01-04", "value": 103.0},
            {"timestamp": "2024-01-05", "value": 104.0},
            {"timestamp": "2024-01-06", "value": 105.0},
        ]

        result = _build_preview_payload(points, "D", min_rows=6)

        assert "points" in result
        assert "total_rows" in result
        assert "start_date" in result
        assert "end_date" in result
        assert result["total_rows"] == 6

    def test_build_insufficient_rows(self):
        """测试行数不足"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _build_preview_payload

        with pytest.raises(ValueError, match="至少需要"):
            _build_preview_payload([{"timestamp": "2024-01-01", "value": 100.0}], "D", min_rows=6)

    def test_build_empty_input(self):
        """测试空输入"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _build_preview_payload

        with pytest.raises(ValueError, match="至少需要"):
            _build_preview_payload([], "D", min_rows=6)


class TestLoadMooketSeries:
    """测试 _load_mooket_series 函数"""

    def test_load_mooket_returns_list(self):
        """测试 mooket 数据加载返回列表（mock DB）"""
        from unittest.mock import patch

        from backend.src.apps.market_data.infrastructure.market_data_adapter import _load_mooket_series

        # mock pd.read_sql_query 避免真实 DB 访问和 SQLAlchemy 版本兼容问题
        fake_df = pd.DataFrame(
            [
                {"timestamp": "2024-01-01", "value": 100.0},
                {"timestamp": "2024-01-02", "value": 101.0},
            ]
        )
        with patch(
            "backend.src.apps.market_data.infrastructure.market_data_adapter.pd.read_sql_query", return_value=fake_df
        ):
            result = _load_mooket_series("price", None, None)

        assert isinstance(result, list)
        assert len(result) == 2

    def test_load_mooket_invalid_field(self):
        """测试 mooket 非价格字段报错"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _load_mooket_series

        with pytest.raises(ValueError, match="仅支持价格字段"):
            _load_mooket_series("volume", None, None)


# ── 公开函数测试 ─────────────────────────────────────────────────────────────


class TestPreviewProjectSeries:
    """测试 preview_project_series 函数"""

    def test_preview_roujiaosuo(self):
        """测试预览肉交所数据"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import preview_project_series

        with patch(
            "backend.src.apps.market_data.infrastructure.market_data_adapter._load_roujiaosuo_series"
        ) as mock_load:
            mock_load.return_value = [
                {"timestamp": "2024-01-01", "value": 100.0},
                {"timestamp": "2024-01-02", "value": 101.0},
                {"timestamp": "2024-01-03", "value": 102.0},
                {"timestamp": "2024-01-04", "value": 103.0},
                {"timestamp": "2024-01-05", "value": 104.0},
                {"timestamp": "2024-01-06", "value": 105.0},
            ]

            result = preview_project_series(
                source_key="market-data:roujiaosuo",
                field="price",
            )

        assert result["source_key"] == "market-data:roujiaosuo"
        assert result["field"] == "price"
        assert "points" in result
        assert "preview" in result

    def test_preview_quant_akshare(self):
        """测试预览量化数据"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import preview_project_series

        with patch("backend.src.apps.market_data.infrastructure.market_data_adapter._load_quant_series") as mock_load:
            mock_load.return_value = {
                "points": [
                    {"timestamp": "2024-01-01", "close": 100.0, "value": 100.0},
                    {"timestamp": "2024-01-02", "close": 101.0, "value": 101.0},
                    {"timestamp": "2024-01-03", "close": 102.0, "value": 102.0},
                    {"timestamp": "2024-01-04", "close": 103.0, "value": 103.0},
                    {"timestamp": "2024-01-05", "close": 104.0, "value": 104.0},
                    {"timestamp": "2024-01-06", "close": 105.0, "value": 105.0},
                ],
                "source_status": {
                    "symbol": "000001.SZ",
                    "connected": True,
                    "status": "ready",
                    "provider_message": "测试",
                },
            }

            result = preview_project_series(
                source_key="quant:akshare",
                field="close",
                symbol="000001.SZ",
            )

        assert result["source_key"] == "quant:akshare"
        assert "source_status" in result

    def test_preview_unsupported_source(self):
        """测试不支持的数据源"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import preview_project_series

        with pytest.raises(ValueError, match="不支持的项目数据源预检查"):
            preview_project_series(
                source_key="unsupported:source",
                field="price",
            )


class TestTestProjectSource:
    """测试 test_project_source 函数"""

    def test_test_xtquant_unavailable(self):
        """测试 xtquant 不可用"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import test_project_source

        with patch(
            "backend.src.apps.market_data.infrastructure.market_data_adapter._probe_xtquant_status"
        ) as mock_probe:
            mock_probe.return_value = {
                "symbol": "000001.SZ",
                "connected": False,
                "status": "unavailable",
            }

            result = test_project_source("quant:xtquant", "000001.SZ")

        assert result["connected"] is False
        assert result["status"] == "unavailable"

    def test_test_akshare_success(self):
        """测试 akshare 连接成功"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import test_project_source

        with patch("backend.src.apps.market_data.infrastructure.market_data_adapter.DataAPI") as MockDataAPI:
            mock_api = MagicMock()
            mock_api.get_kline.return_value = [{"close": 100.0}]
            MockDataAPI.return_value = mock_api

            result = test_project_source("quant:akshare", "000001.SZ")

        assert result["connected"] is True
        assert result["status"] == "ready"

    def test_test_unsupported_source(self):
        """测试不支持的数据源"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import test_project_source

        with pytest.raises(ValueError, match="当前来源不支持单独测试连接"):
            test_project_source("unsupported:source")


class TestGetProjectSeries:
    """测试 get_project_series 函数"""

    def test_get_roujiaosuo_series(self):
        """测试获取肉交所数据"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import get_project_series

        with patch(
            "backend.src.apps.market_data.infrastructure.market_data_adapter._load_roujiaosuo_series"
        ) as mock_load:
            mock_load.return_value = [
                {"timestamp": "2024-01-01", "value": 100.0},
                {"timestamp": "2024-01-02", "value": 101.0},
                {"timestamp": "2024-01-03", "value": 102.0},
                {"timestamp": "2024-01-04", "value": 103.0},
                {"timestamp": "2024-01-05", "value": 104.0},
                {"timestamp": "2024-01-06", "value": 105.0},
            ]

            result = get_project_series(
                source_key="market-data:roujiaosuo",
                field="price",
            )

        assert result["source_key"] == "market-data:roujiaosuo"
        assert "points" in result

    def test_get_unsupported_source(self):
        """测试不支持的数据源"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import get_project_series

        with pytest.raises(ValueError, match="不支持的项目数据源"):
            get_project_series(
                source_key="unsupported:source",
                field="price",
            )

    def test_get_empty_field(self):
        """测试空字段"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import get_project_series

        with pytest.raises(ValueError, match="项目数据字段不能为空"):
            get_project_series(
                source_key="market-data:roujiaosuo",
                field="",
            )


class TestGetMarketSeries:
    """测试 get_market_series 函数"""

    def test_get_market_series_demo(self):
        """测试获取示例市场数据"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import get_market_series

        result = get_market_series(
            source="demo",
            symbol="000001.SZ",
            start_date="2024-01-01",
            end_date="2024-01-10",
            frequency="D",
        )

        assert result["source"] == "demo"
        assert result["symbol"] == "000001.SZ"
        assert len(result["points"]) > 0
        assert "timestamp" in result["points"][0]

    def test_get_market_series_unsupported_source(self):
        """测试不支持的数据源"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import get_market_series

        with pytest.raises(ValueError, match="不支持的行情源"):
            get_market_series(
                source="unsupported",
                symbol="000001.SZ",
                start_date="2024-01-01",
                end_date="2024-01-10",
                frequency="D",
            )

    def test_get_market_series_empty_range(self):
        """测试空时间范围"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import get_market_series

        # demo 源总是返回数据，即使日期范围为空也会生成示例数据
        result = get_market_series(
            source="demo",
            symbol="000001.SZ",
            start_date="2030-01-01",
            end_date="2030-01-01",
            frequency="D",
        )

        # demo 源会生成模拟数据，不会抛出异常
        assert result["source"] == "demo"


# ── 常量测试 ─────────────────────────────────────────────────────────────────


class TestConstants:
    """测试模块常量"""

    def test_supported_sources(self):
        """测试支持的行情源"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _SUPPORTED_SOURCES

        assert "demo" in _SUPPORTED_SOURCES
        assert "akshare" in _SUPPORTED_SOURCES
        assert "xtquant" in _SUPPORTED_SOURCES

    def test_project_source_labels(self):
        """测试项目源标签"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _PROJECT_SOURCE_LABELS

        assert "market-data:roujiaosuo" in _PROJECT_SOURCE_LABELS
        assert "market-data:beefo" in _PROJECT_SOURCE_LABELS
        assert "quant:akshare" in _PROJECT_SOURCE_LABELS

    def test_quant_source_alias(self):
        """测试量化源别名"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _QUANT_SOURCE_ALIAS

        assert _QUANT_SOURCE_ALIAS["quant:akshare"] == "akshare"
        assert _QUANT_SOURCE_ALIAS["quant:xtquant"] == "xtquant"

    def test_quant_default_symbols(self):
        """测试量化默认标的"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _QUANT_DEFAULT_SYMBOLS

        assert "000001.SZ" in _QUANT_DEFAULT_SYMBOLS.values()

    def test_project_field_labels(self):
        """测试项目字段标签"""
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _PROJECT_FIELD_LABELS

        assert _PROJECT_FIELD_LABELS["close"] == "收盘价"
        assert _PROJECT_FIELD_LABELS["volume"] == "成交量"
        assert _PROJECT_FIELD_LABELS["price"] == "价格"
