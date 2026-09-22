"""utils 模块测试（backtest_helpers, computation_cache, quant_source, sse）。

从 test_backtrader_misc_boost.py 拆分而来（原文件 2489 行，按功能模块拆分）。
"""

import asyncio
import logging
from datetime import datetime
from unittest.mock import MagicMock

import numpy as np
import pandas as pd
import pytest

logger = logging.getLogger(__name__)


# --- backtest_helpers.py ---


class TestParseSummaryMetric:
    def test_none_summary(self):
        from backend.src.shared.common.backtest_helpers import parse_summary_metric

        assert parse_summary_metric(None, "key") is None

    def test_missing_key(self):
        from backend.src.shared.common.backtest_helpers import parse_summary_metric

        assert parse_summary_metric({"a": 1}, "b") is None

    def test_int_value(self):
        from backend.src.shared.common.backtest_helpers import parse_summary_metric

        assert parse_summary_metric({"total_return": 15}, "total_return") == 15.0

    def test_float_value(self):
        from backend.src.shared.common.backtest_helpers import parse_summary_metric

        assert parse_summary_metric({"sharpe": 1.5}, "sharpe") == 1.5

    def test_percentage_string(self):
        from backend.src.shared.common.backtest_helpers import parse_summary_metric

        assert parse_summary_metric({"win_rate": "60.5%"}, "win_rate") == 60.5

    def test_comma_string(self):
        from backend.src.shared.common.backtest_helpers import parse_summary_metric

        assert parse_summary_metric({"amount": "1,000.50"}, "amount") == 1000.50

    def test_non_numeric_string(self):
        from backend.src.shared.common.backtest_helpers import parse_summary_metric

        assert parse_summary_metric({"name": "test"}, "name") is None


class TestHistoryToNumber:
    def test_none(self):
        from backend.src.shared.common.backtest_helpers import history_to_number

        assert history_to_number(None) == 0.0

    def test_bool_true(self):
        from backend.src.shared.common.backtest_helpers import history_to_number

        assert history_to_number(True) == 1.0

    def test_bool_false(self):
        from backend.src.shared.common.backtest_helpers import history_to_number

        assert history_to_number(False) == 0.0

    def test_int(self):
        from backend.src.shared.common.backtest_helpers import history_to_number

        assert history_to_number(42) == 42.0

    def test_float(self):
        from backend.src.shared.common.backtest_helpers import history_to_number

        assert history_to_number(3.14) == 3.14

    def test_nan(self):
        from backend.src.shared.common.backtest_helpers import history_to_number

        assert history_to_number(float("nan")) == 0.0

    def test_inf(self):
        from backend.src.shared.common.backtest_helpers import history_to_number

        assert history_to_number(float("inf")) == 0.0

    def test_neg_inf(self):
        from backend.src.shared.common.backtest_helpers import history_to_number

        assert history_to_number(float("-inf")) == 0.0

    def test_percentage_string(self):
        from backend.src.shared.common.backtest_helpers import history_to_number

        assert history_to_number("15.5%") == 15.5

    def test_empty_string(self):
        from backend.src.shared.common.backtest_helpers import history_to_number

        assert history_to_number("") == 0.0

    def test_invalid_string(self):
        from backend.src.shared.common.backtest_helpers import history_to_number

        assert history_to_number("abc") == 0.0

    def test_list(self):
        from backend.src.shared.common.backtest_helpers import history_to_number

        assert history_to_number([1, 2, 3]) == 0.0

    def test_dict(self):
        from backend.src.shared.common.backtest_helpers import history_to_number

        assert history_to_number({"a": 1}) == 0.0


# --- computation_cache.py ---


class TestSerializeDeserialize:
    def test_dataframe_roundtrip(self):
        from backend.src.shared.common.computation_cache import _deserialize, _serialize

        df = pd.DataFrame({"a": [1, 2, 3], "b": [4.0, 5.0, 6.0]})
        serialized = _serialize(df)
        assert serialized["__type__"] == "DataFrame"
        restored = _deserialize(serialized)
        pd.testing.assert_frame_equal(restored, df)

    def test_series_roundtrip(self):
        from backend.src.shared.common.computation_cache import _deserialize, _serialize

        s = pd.Series([1, 2, 3], name="test")
        serialized = _serialize(s)
        assert serialized["__type__"] == "Series"
        restored = _deserialize(serialized)
        pd.testing.assert_series_equal(restored, s)

    def test_ndarray_roundtrip(self):
        from backend.src.shared.common.computation_cache import _deserialize, _serialize

        arr = np.array([1, 2, 3], dtype=np.float64)
        serialized = _serialize(arr)
        assert serialized["__type__"] == "ndarray"
        restored = _deserialize(serialized)
        np.testing.assert_array_equal(restored, arr)

    def test_datetime_roundtrip(self):
        from backend.src.shared.common.computation_cache import _deserialize, _serialize

        dt = pd.Timestamp("2024-01-15")
        serialized = _serialize(dt)
        assert serialized["__type__"] == "datetime"
        restored = _deserialize(serialized)
        assert restored == dt

    def test_bytes_roundtrip(self):
        from backend.src.shared.common.computation_cache import _deserialize, _serialize

        b = b"hello world"
        serialized = _serialize(b)
        assert serialized["__type__"] == "bytes"
        restored = _deserialize(serialized)
        assert restored == b

    def test_set_roundtrip(self):
        from backend.src.shared.common.computation_cache import _deserialize, _serialize

        s = {3, 1, 2}
        serialized = _serialize(s)
        assert serialized["__type__"] == "set"
        restored = _deserialize(serialized)
        assert restored == s

    def test_numpy_float(self):
        from backend.src.shared.common.computation_cache import _serialize

        val = np.float64(3.14)
        serialized = _serialize(val)
        assert serialized == 3.14

    def test_numpy_int(self):
        from backend.src.shared.common.computation_cache import _serialize

        val = np.int64(42)
        serialized = _serialize(val)
        assert serialized == 42

    def test_nested_dict(self):
        from backend.src.shared.common.computation_cache import _deserialize, _serialize

        data = {"a": [1, 2], "b": {"c": 3}}
        result = _deserialize(_serialize(data))
        assert result == data

    def test_plain_values_passthrough(self):
        from backend.src.shared.common.computation_cache import _serialize

        assert _serialize("hello") == "hello"
        assert _serialize(42) == 42
        assert _serialize(True) is True
        assert _serialize(None) is None


class TestGenerateCacheKey:
    def test_deterministic(self):
        from backend.src.shared.common.computation_cache import _generate_cache_key

        k1 = _generate_cache_key("func", "ns", (1, 2), {"a": 3})
        k2 = _generate_cache_key("func", "ns", (1, 2), {"a": 3})
        assert k1 == k2

    def test_different_args(self):
        from backend.src.shared.common.computation_cache import _generate_cache_key

        k1 = _generate_cache_key("func", "ns", (1,), {})
        k2 = _generate_cache_key("func", "ns", (2,), {})
        assert k1 != k2

    def test_key_format(self):
        from backend.src.shared.common.computation_cache import _generate_cache_key

        key = _generate_cache_key("my_func", "my_ns", (), {})
        assert key.startswith("comp:my_ns:my_func:")


class TestCacheStats:
    def test_initial_stats(self):
        from backend.src.shared.common.computation_cache import get_cache_stats

        stats = get_cache_stats()
        assert stats["hits"] == 0
        assert stats["misses"] == 0
        assert stats["hit_rate"] == 0.0

    def test_cache_info_no_manager(self):
        from backend.src.shared.common.computation_cache import cache_info

        info = cache_info()
        assert info["enabled"] is False


class TestComputationCache:
    def test_disabled_when_no_manager(self):
        from backend.src.shared.common.computation_cache import ComputationCache

        cache = ComputationCache(cache_manager=None)
        assert cache.enabled is False

    def test_decorator_passthrough_when_disabled(self):
        from backend.src.shared.common.computation_cache import ComputationCache

        cache = ComputationCache(cache_manager=None)

        @cache.cached(namespace="test")
        def add(a, b):
            return a + b

        assert add(1, 2) == 3

    def test_with_mock_manager(self):
        from backend.src.shared.common.computation_cache import ComputationCache

        mock_mgr = MagicMock()
        mock_mgr.get.return_value = None
        cache = ComputationCache(cache_manager=mock_mgr, enabled=True)

        @cache.cached(namespace="test", ttl=60)
        def multiply(a, b):
            return a * b

        result = multiply(3, 4)
        assert result == 12
        mock_mgr.set.assert_called_once()


class TestSetGetCacheManager:
    def test_set_and_get(self):
        from backend.src.shared.common.computation_cache import get_cache_manager, set_cache_manager

        mock_mgr = MagicMock()
        set_cache_manager(mock_mgr)
        assert get_cache_manager() is mock_mgr
        # Reset
        import backend.src.shared.common.computation_cache as cc_mod

        cc_mod._global_cache_manager = None


class TestInvalidate:
    def test_invalidate_no_manager(self):
        import backend.src.shared.common.computation_cache as cc_mod
        from backend.src.shared.common.computation_cache import invalidate

        old = cc_mod._global_cache_manager
        cc_mod._global_cache_manager = None
        invalidate("test")  # Should not raise
        cc_mod._global_cache_manager = old


# --- quant_source.py ---


class TestNormalizeQuantSource:
    def test_none_returns_akshare(self):
        from backend.src.shared.common.quant_source import normalize_quant_source

        assert normalize_quant_source(None) == "akshare"

    def test_empty_returns_akshare(self):
        from backend.src.shared.common.quant_source import normalize_quant_source

        assert normalize_quant_source("") == "akshare"

    def test_auto_returns_akshare(self):
        from backend.src.shared.common.quant_source import normalize_quant_source

        assert normalize_quant_source("auto") == "akshare"

    def test_qmt_returns_xtquant(self):
        from backend.src.shared.common.quant_source import normalize_quant_source

        assert normalize_quant_source("qmt") == "xtquant"

    def test_csv_blocked(self):
        from backend.src.shared.common.quant_source import normalize_quant_source

        assert normalize_quant_source("csv") == "akshare"

    def test_csv_allowed(self):
        from backend.src.shared.common.quant_source import normalize_quant_source

        assert normalize_quant_source("csv", allow_csv=True) == "csv"

    def test_xtquant_passthrough(self):
        from backend.src.shared.common.quant_source import normalize_quant_source

        assert normalize_quant_source("xtquant") == "xtquant"

    def test_akshare_passthrough(self):
        from backend.src.shared.common.quant_source import normalize_quant_source

        assert normalize_quant_source("akshare") == "akshare"

    def test_tushare_passthrough(self):
        from backend.src.shared.common.quant_source import normalize_quant_source

        assert normalize_quant_source("tushare") == "tushare"

    def test_unknown_returns_akshare(self):
        from backend.src.shared.common.quant_source import normalize_quant_source

        assert normalize_quant_source("unknown_source") == "akshare"

    def test_case_insensitive(self):
        from backend.src.shared.common.quant_source import normalize_quant_source

        assert normalize_quant_source("XTQUANT") == "xtquant"
        assert normalize_quant_source("  akshare  ") == "akshare"


class TestNormalizeBacktestSource:
    def test_csv_allowed(self):
        from backend.src.shared.common.quant_source import normalize_backtest_source

        assert normalize_backtest_source("csv") == "csv"

    def test_none_defaults(self):
        from backend.src.shared.common.quant_source import normalize_backtest_source

        assert normalize_backtest_source(None) == "akshare"


# --- sse.py ---


class TestSanitizeSsePayload:
    def test_none(self):
        from backend.src.shared.common.sse import sanitize_sse_payload

        assert sanitize_sse_payload(None) is None

    def test_primitives(self):
        from backend.src.shared.common.sse import sanitize_sse_payload

        assert sanitize_sse_payload("hello") == "hello"
        assert sanitize_sse_payload(42) == 42
        assert sanitize_sse_payload(3.14) == 3.14
        assert sanitize_sse_payload(True) is True

    def test_dict(self):
        from backend.src.shared.common.sse import sanitize_sse_payload

        result = sanitize_sse_payload({"a": 1, "b": "two"})
        assert result == {"a": 1, "b": "two"}

    def test_nested_dict(self):
        from backend.src.shared.common.sse import sanitize_sse_payload

        result = sanitize_sse_payload({"outer": {"inner": 1}})
        assert result == {"outer": {"inner": 1}}

    def test_list(self):
        from backend.src.shared.common.sse import sanitize_sse_payload

        assert sanitize_sse_payload([1, 2, 3]) == [1, 2, 3]

    def test_numpy_float(self):
        from backend.src.shared.common.sse import sanitize_sse_payload

        result = sanitize_sse_payload(np.float64(3.14))
        assert result == 3.14

    def test_numpy_array(self):
        from backend.src.shared.common.sse import sanitize_sse_payload

        result = sanitize_sse_payload(np.array([1, 2, 3]))
        assert result == [1, 2, 3]

    def test_datetime(self):
        from backend.src.shared.common.sse import sanitize_sse_payload

        dt = datetime(2024, 1, 15)
        result = sanitize_sse_payload(dt)
        assert "2024" in result

    def test_type_object(self):
        from backend.src.shared.common.sse import sanitize_sse_payload

        result = sanitize_sse_payload(int)
        assert "int" in result

    def test_set_converted_to_list(self):
        from backend.src.shared.common.sse import sanitize_sse_payload

        result = sanitize_sse_payload({1, 2, 3})
        assert isinstance(result, list)
        assert set(result) == {1, 2, 3}

    def test_object_with_dict(self):
        from backend.src.shared.common.sse import sanitize_sse_payload

        class Obj:
            def __init__(self):
                self.x = 1
                self.y = "hello"

        result = sanitize_sse_payload(Obj())
        assert result["x"] == 1
        assert result["y"] == "hello"

    def test_bytes_fallback(self):
        from backend.src.shared.common.sse import sanitize_sse_payload

        result = sanitize_sse_payload(b"hello")
        assert isinstance(result, str)

    def test_tuple_converted_to_list(self):
        from backend.src.shared.common.sse import sanitize_sse_payload

        result = sanitize_sse_payload((1, 2))
        assert result == [1, 2]


class TestFormatSseEvent:
    def test_basic_format(self):
        from backend.src.shared.common.sse import format_sse_event

        result = format_sse_event({"msg": "hello"}, event="message")
        assert "event: message" in result
        assert '"msg"' in result
        assert '"hello"' in result
        assert result.endswith("\n\n")

    def test_default_event(self):
        from backend.src.shared.common.sse import format_sse_event

        result = format_sse_event({"a": 1})
        assert "event: message" in result

    def test_nested_data(self):
        from backend.src.shared.common.sse import format_sse_event

        result = format_sse_event({"outer": {"inner": np.float64(1.5)}})
        assert "1.5" in result


class TestSSEStreamManager:
    def test_register_and_has(self):
        from backend.src.shared.common.sse import SSEStreamManager

        mgr = SSEStreamManager()
        mgr.register("task-1")
        assert mgr.has_task("task-1")
        assert not mgr.has_task("task-2")

    def test_cleanup(self):
        from backend.src.shared.common.sse import SSEStreamManager

        mgr = SSEStreamManager()
        mgr.register("task-1")
        mgr.cleanup("task-1")
        assert not mgr.has_task("task-1")

    def test_cancel_not_cancelled(self):
        from backend.src.shared.common.sse import SSEStreamManager

        mgr = SSEStreamManager()
        mgr.register("task-1")
        assert mgr.is_cancelled("task-1") is False

    def test_cancel_set_and_check(self):
        from backend.src.shared.common.sse import SSEStreamManager

        mgr = SSEStreamManager()
        event = mgr.register("task-1")
        event.set()
        assert mgr.is_cancelled("task-1") is True

    def test_assert_not_cancelled_ok(self):
        from backend.src.shared.common.sse import SSEStreamManager

        mgr = SSEStreamManager()
        mgr.register("task-1")
        mgr.assert_not_cancelled("task-1")  # Should not raise

    def test_assert_not_cancelled_raises(self):
        from backend.src.shared.common.sse import SSEStreamManager

        mgr = SSEStreamManager()
        event = mgr.register("task-1")
        event.set()
        with pytest.raises(asyncio.CancelledError):
            mgr.assert_not_cancelled("task-1")

    def test_get_cancel_event(self):
        from backend.src.shared.common.sse import SSEStreamManager

        mgr = SSEStreamManager()
        event = mgr.register("task-1")
        assert mgr.get_cancel_event("task-1") is event
        assert mgr.get_cancel_event("nonexistent") is None

    def test_is_cancelled_nonexistent(self):
        from backend.src.shared.common.sse import SSEStreamManager

        mgr = SSEStreamManager()
        assert mgr.is_cancelled("nonexistent") is False


class TestCreateSseStreamResponse:
    def test_creates_response(self):
        from backend.src.shared.common.sse import create_sse_stream_response

        def gen():
            yield "data: test\n\n"

        response = create_sse_stream_response(gen())
        assert response.media_type == "text/event-stream"
        # Headers are lowercase in starlette
        headers_dict = dict(response.headers)
        assert "cache-control" in headers_dict or "Cache-Control" in headers_dict
