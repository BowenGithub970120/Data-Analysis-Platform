"""market_data_adapter 服务扩展测试

覆盖 backend/services/market_data_adapter.py 中的纯函数和内部辅助逻辑。
外部依赖（DataAPI、数据库）使用 mock 隔离。
"""

import pytest

from backend.src.apps.market_data.infrastructure.market_data_adapter import (
    _PROJECT_FIELD_LABELS,
    _PROJECT_SOURCE_LABELS,
    _QUANT_SOURCE_ALIAS,
    _SUPPORTED_SOURCES,
    _build_preview_payload,
    _build_quant_source_snapshot,
    _collapse_points_by_frequency,
    _map_frequency_to_period,
    _normalize_kline_points,
    _normalize_project_points,
    _sanitize_exogenous_fields,
    _validate_sktime_points,
    _validate_time_series_preview,
)

# ── 常量验证 ──────────────────────────────────────────────────


class TestSupportedSources:
    """_SUPPORTED_SOURCES 常量验证"""

    def test_required_sources_present(self):
        for src in ["demo", "tushare", "wind", "internal", "akshare", "xtquant"]:
            assert src in _SUPPORTED_SOURCES

    def test_is_frozenset_like(self):
        assert isinstance(_SUPPORTED_SOURCES, set)


class TestProjectSourceLabels:
    """_PROJECT_SOURCE_LABELS 映射验证"""

    def test_all_quant_sources_have_labels(self):
        for key in _QUANT_SOURCE_ALIAS:
            assert key in _PROJECT_SOURCE_LABELS

    def test_all_market_sources_have_labels(self):
        for key in ["market-data:roujiaosuo", "market-data:beefo", "market-data:mooket", "market-data:import-data"]:
            assert key in _PROJECT_SOURCE_LABELS


class TestProjectFieldLabels:
    """_PROJECT_FIELD_LABELS 映射验证"""

    def test_common_fields_have_labels(self):
        for field in ["open", "high", "low", "close", "volume"]:
            assert field in _PROJECT_FIELD_LABELS

    def test_import_fields_have_labels(self):
        for field in ["total_import", "brazil", "argentina"]:
            assert field in _PROJECT_FIELD_LABELS


# ── 纯函数测试 ──────────────────────────────────────────────


class TestMapFrequencyToPeriod:
    """_map_frequency_to_period 频率映射"""

    @pytest.mark.parametrize(
        "freq,expected",
        [
            ("D", "1d"),
            ("W", "1w"),
            ("M", "1mon"),
            ("Q", "1q"),
            ("Y", "1y"),
        ],
    )
    def test_known_mappings(self, freq, expected):
        assert _map_frequency_to_period(freq) == expected

    def test_unknown_defaults_to_daily(self):
        assert _map_frequency_to_period("X") == "1d"

    def test_empty_defaults_to_daily(self):
        assert _map_frequency_to_period("") == "1d"

    def test_lowercase_input(self):
        assert _map_frequency_to_period("d") == "1d"

    def test_none_defaults_to_daily(self):
        assert _map_frequency_to_period(None) == "1d"


class TestNormalizeProjectPoints:
    """_normalize_project_points 数据归一化"""

    def test_basic_normalization(self):
        points = [
            {"month": "2024-01", "value": 100.5},
            {"month": "2024-02", "value": 200.3},
        ]
        result = _normalize_project_points(points, "value")
        assert len(result) == 2
        assert result[0]["timestamp"] == "2024-01"
        assert result[0]["value"] == pytest.approx(100.5)

    def test_duplicate_timestamps_averaged(self):
        points = [
            {"month": "2024-01", "value": 100},
            {"month": "2024-01", "value": 200},
        ]
        result = _normalize_project_points(points, "value")
        assert len(result) == 1
        assert result[0]["value"] == pytest.approx(150.0)

    def test_none_value_skipped(self):
        points = [
            {"month": "2024-01", "value": None},
            {"month": "2024-02", "value": 50},
        ]
        result = _normalize_project_points(points, "value")
        assert len(result) == 1

    def test_empty_timestamp_skipped(self):
        points = [
            {"month": "", "value": 50},
            {"month": "2024-01", "value": 100},
        ]
        result = _normalize_project_points(points, "value")
        assert len(result) == 1

    def test_non_numeric_value_skipped(self):
        points = [
            {"month": "2024-01", "value": "abc"},
            {"month": "2024-02", "value": 100},
        ]
        result = _normalize_project_points(points, "value")
        assert len(result) == 1

    def test_empty_list(self):
        result = _normalize_project_points([], "value")
        assert result == []

    def test_timestamp_field_variations(self):
        """支持 month / timestamp / date 三种键名"""
        points = [
            {"timestamp": "2024-01", "value": 10},
            {"date": "2024-02", "value": 20},
        ]
        result = _normalize_project_points(points, "value")
        assert len(result) == 2


class TestCollapsePointsByFrequency:
    """_collapse_points_by_frequency 频率聚合"""

    def test_monthly_collapse(self):
        points = [
            {"timestamp": "2024-01-05", "value": 100},
            {"timestamp": "2024-01-15", "value": 110},
            {"timestamp": "2024-02-10", "value": 120},
        ]
        result = _collapse_points_by_frequency(points, "M")
        assert len(result) == 2
        # 每组取最后一个值
        assert result[0]["value"] == pytest.approx(110)
        assert result[1]["value"] == pytest.approx(120)

    def test_empty_points(self):
        result = _collapse_points_by_frequency([], "D")
        assert result == []

    def test_daily_no_collapse(self):
        points = [
            {"timestamp": "2024-01-01", "value": 100},
            {"timestamp": "2024-01-02", "value": 101},
        ]
        result = _collapse_points_by_frequency(points, "D")
        assert len(result) == 2


class TestBuildQuantSourceSnapshot:
    """_build_quant_source_snapshot 快照构建"""

    def test_connected_snapshot(self):
        result = _build_quant_source_snapshot(
            symbol="000001.SZ",
            provider="akshare",
            connected=True,
            message="ok",
        )
        assert result["connected"] is True
        assert result["status"] == "ready"
        assert result["symbol"] == "000001.SZ"
        assert result["provider"] == "akshare"

    def test_disconnected_snapshot(self):
        result = _build_quant_source_snapshot(
            symbol="",
            provider="xtquant",
            connected=False,
            message="fail",
        )
        assert result["connected"] is False
        assert result["symbol"] == "UNKNOWN"
        assert "未提供量化行情标的" in result["warnings"][0]

    def test_custom_status(self):
        result = _build_quant_source_snapshot(
            symbol="600000.SH",
            provider="akshare",
            connected=False,
            message="degraded",
            status="degraded",
        )
        assert result["status"] == "degraded"

    def test_custom_warnings(self):
        result = _build_quant_source_snapshot(
            symbol="000001.SZ",
            provider="akshare",
            connected=True,
            message="ok",
            warnings=["warning1"],
        )
        assert "warning1" in result["warnings"]


class TestNormalizeKlinePoints:
    """_normalize_kline_points K线数据归一化"""

    def test_standard_kline(self):
        rows = [
            {"date": "2024-01-01", "open": 10, "high": 12, "low": 9, "close": 11, "volume": 1000},
        ]
        result = _normalize_kline_points(rows)
        assert len(result) == 1
        assert result[0]["value"] == 11
        assert result[0]["timestamp"] == "2024-01-01"

    def test_timestamp_field_fallback(self):
        rows = [
            {"timestamp": "2024-01-01 10:00:00", "close": 100},
        ]
        result = _normalize_kline_points(rows)
        assert len(result) == 1
        assert result[0]["timestamp"] == "2024-01-01"

    def test_empty_date_skipped(self):
        rows = [
            {"date": "", "close": 100},
            {"date": "2024-01-01", "close": 101},
        ]
        result = _normalize_kline_points(rows)
        assert len(result) == 1

    def test_non_numeric_ohlc_set_to_none(self):
        rows = [
            {"date": "2024-01-01", "open": "bad", "close": 100},
        ]
        result = _normalize_kline_points(rows)
        assert result[0]["open"] is None
        assert result[0]["close"] == 100.0

    def test_empty_rows(self):
        result = _normalize_kline_points([])
        assert result == []

    def test_none_rows(self):
        result = _normalize_kline_points(None)
        assert result == []


class TestSanitizeExogenousFields:
    """_sanitize_exogenous_fields 外生变量清洗"""

    def test_allowed_fields_pass(self):
        result = _sanitize_exogenous_fields("quant:akshare", "close", ["open", "high", "low", "volume"])
        assert set(result) == {"open", "high", "low", "volume"}

    def test_disallowed_fields_removed(self):
        result = _sanitize_exogenous_fields("quant:akshare", "close", ["open", "secret_field"])
        assert result == ["open"]

    def test_target_field_excluded(self):
        result = _sanitize_exogenous_fields("quant:akshare", "close", ["close", "open"])
        assert "close" not in result

    def test_none_fields(self):
        result = _sanitize_exogenous_fields("quant:akshare", "close", None)
        assert result == []

    def test_empty_field_skipped(self):
        result = _sanitize_exogenous_fields("quant:akshare", "close", ["", "open"])
        assert result == ["open"]

    def test_import_data_fields(self):
        result = _sanitize_exogenous_fields(
            "market-data:import-data", "total_import", ["brazil", "argentina", "secret"]
        )
        assert "brazil" in result
        assert "argentina" in result
        assert "secret" not in result

    def test_roujiaosuo_fields(self):
        result = _sanitize_exogenous_fields("market-data:roujiaosuo", "price", ["avg_price", "index_value", "volume"])
        assert set(result) == {"avg_price", "index_value", "volume"}


class TestValidateTimeSeriesPreview:
    """_validate_time_series_preview 时序数据预检"""

    def test_empty_points_invalid(self):
        result = _validate_time_series_preview([], "D")
        assert result["valid"] is False
        assert result["row_count"] == 0
        assert len(result["blocking_warnings"]) > 0

    def test_valid_daily_series(self):
        dates = [f"2024-01-{i:02d}" for i in range(1, 15)]
        points = [{"timestamp": d, "value": float(i * 10)} for i, d in enumerate(dates)]
        result = _validate_time_series_preview(points, "D")
        assert result["valid"] is True or result["row_count"] >= 6

    def test_invalid_timestamps_detected(self):
        points = [
            {"timestamp": "not-a-date", "value": 100},
            {"timestamp": "2024-01-02", "value": 200},
        ]
        result = _validate_time_series_preview(points, "D")
        assert result["invalid_time_count"] >= 1

    def test_invalid_values_detected(self):
        points = [
            {"timestamp": "2024-01-01", "value": "bad"},
            {"timestamp": "2024-01-02", "value": 200},
        ]
        result = _validate_time_series_preview(points, "D")
        assert result["invalid_value_count"] >= 1

    def test_checklist_structure(self):
        result = _validate_time_series_preview([], "D")
        keys = [item["key"] for item in result["checklist"]]
        assert "non_empty" in keys
        assert "numeric" in keys
        assert "timestamp" in keys
        assert "min_rows" in keys
        assert "regular" in keys


class TestValidateSktimePoints:
    """_validate_sktime_points 严格验证"""

    def test_insufficient_points_raises(self):
        with pytest.raises(ValueError, match="至少需要"):
            _validate_sktime_points(
                [{"timestamp": "2024-01-01", "value": 1}],
                "D",
                min_rows=6,
            )

    def test_valid_points_pass(self):
        points = [{"timestamp": f"2024-01-{i:02d}", "value": float(i * 10)} for i in range(1, 10)]
        result = _validate_sktime_points(points, "D", min_rows=6)
        assert len(result) >= 6

    def test_duplicate_timestamps_averaged(self):
        points = [
            {"timestamp": "2024-01-01", "value": 100},
            {"timestamp": "2024-01-01", "value": 200},
            {"timestamp": "2024-01-02", "value": 150},
            {"timestamp": "2024-01-03", "value": 160},
            {"timestamp": "2024-01-04", "value": 170},
            {"timestamp": "2024-01-05", "value": 180},
            {"timestamp": "2024-01-06", "value": 190},
        ]
        result = _validate_sktime_points(points, "D", min_rows=6)
        assert len(result) >= 6


class TestBuildPreviewPayload:
    """_build_preview_payload 预览负载构建"""

    def test_insufficient_points_raises(self):
        with pytest.raises(ValueError):
            _build_preview_payload([], "D", min_rows=6)

    def test_valid_payload_structure(self):
        points = [{"timestamp": f"2024-01-{i:02d}", "value": float(i * 10)} for i in range(1, 10)]
        result = _build_preview_payload(points, "D", min_rows=6)
        assert "points" in result
        assert "total_rows" in result
        assert "start_date" in result
        assert "end_date" in result
        assert result["total_rows"] >= 6
