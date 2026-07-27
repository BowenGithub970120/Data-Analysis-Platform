"""market_data 基础设施层单元测试。

测试 infrastructure/ 下的关键模块：
  - easyxt/core/utils.py：format_symbol, parse_period, safe_float, clean_market_data 等
  - easyxt/core/data_api_utils.py：to_ohlcv_dataframe, _is_proxy_error 等
  - easyxt/core/data_api.py：DataAPI 降级链、实时行情、K线、股票列表
  - easyxt/core/exceptions.py：异常体系
  - infrastructure/repositories.py：InMemory 仓储实现

所有外部依赖（xtquant / akshare / tushare）均通过 conftest.py 的 mock 或 patch 隔离。
"""

from __future__ import annotations

from datetime import date
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from backend.src.apps.market_data.domain.entities import (
    AssetType,
    MarketData,
    Symbol,
)
from backend.src.apps.market_data.infrastructure.easyxt.core.data_api_utils import (
    _format_external_data_error,
    _is_proxy_error,
    _proxy_env_summary,
    to_ohlcv_dataframe,
)
from backend.src.apps.market_data.infrastructure.easyxt.core.exceptions import (
    EasyXTConfigError,
    EasyXTConnectionError,
    EasyXTDataError,
    EasyXTError,
    EasyXTTradeError,
)
from backend.src.apps.market_data.infrastructure.easyxt.core.utils import (
    clean_market_data,
    format_symbol,
    parse_period,
    safe_float,
    safe_int,
    timestamp_to_str,
)
from backend.src.apps.market_data.infrastructure.repositories import (
    InMemoryMarketDataRepository,
    InMemorySymbolRepository,
)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 异常体系测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestExceptions:
    """EasyXT 异常体系测试。"""

    def test_base_error(self) -> None:
        """EasyXTError 是基础异常。"""
        err = EasyXTError("基础错误")
        assert isinstance(err, Exception)
        assert str(err) == "基础错误"

    def test_connection_error_inherits(self) -> None:
        """EasyXTConnectionError 继承自 EasyXTError。"""
        err = EasyXTConnectionError("连接失败")
        assert isinstance(err, EasyXTError)
        assert isinstance(err, Exception)

    def test_data_error_inherits(self) -> None:
        """EasyXTDataError 继承自 EasyXTError。"""
        err = EasyXTDataError("数据错误")
        assert isinstance(err, EasyXTError)

    def test_trade_error_inherits(self) -> None:
        """EasyXTTradeError 继承自 EasyXTError。"""
        err = EasyXTTradeError("交易错误")
        assert isinstance(err, EasyXTError)

    def test_config_error_inherits(self) -> None:
        """EasyXTConfigError 继承自 EasyXTError。"""
        err = EasyXTConfigError("配置错误")
        assert isinstance(err, EasyXTError)

    def test_errors_are_distinct(self) -> None:
        """各异常类型互不相同。"""
        assert EasyXTConnectionError is not EasyXTDataError
        assert EasyXTTradeError is not EasyXTConfigError


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# format_symbol 测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestFormatSymbol:
    """format_symbol 测试。"""

    def test_already_formatted_sz(self) -> None:
        """已含 .SZ 后缀直接返回。"""
        assert format_symbol("000001.SZ") == "000001.SZ"

    def test_already_formatted_sh(self) -> None:
        """已含 .SH 后缀直接返回。"""
        assert format_symbol("600036.SH") == "600036.SH"

    def test_plain_code_sz(self) -> None:
        """6 位代码自动补 SZ。"""
        assert format_symbol("000001") == "000001.SZ"

    def test_plain_code_sh(self) -> None:
        """6 开头代码自动补 SH。"""
        assert format_symbol("600036") == "600036.SH"

    def test_plain_code_bj_8(self) -> None:
        """8 开头代码自动补 BJ。"""
        assert format_symbol("830799") == "830799.BJ"

    def test_plain_code_bj_4(self) -> None:
        """4 开头代码自动补 BJ。"""
        assert format_symbol("430047") == "430047.BJ"

    def test_chuangye_code(self) -> None:
        """3 开头创业板代码补 SZ。"""
        assert format_symbol("300750") == "300750.SZ"

    def test_lowercase_input(self) -> None:
        """小写输入转大写。"""
        assert format_symbol("000001.sz") == "000001.SZ"

    def test_with_exchange_param(self) -> None:
        """手动指定交易所。"""
        assert format_symbol("000001", "SZ") == "000001.SZ"
        assert format_symbol("600036", "SH") == "600036.SH"

    def test_with_spaces(self) -> None:
        """带空格的代码。"""
        assert format_symbol(" 000001 ") == "000001.SZ"

    def test_invalid_length(self) -> None:
        """非 6 位代码返回原值。"""
        result = format_symbol("123")
        assert result == "123"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# parse_period 测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestParsePeriod:
    """parse_period 测试。"""

    def test_known_periods(self) -> None:
        """已知周期直接返回。"""
        assert parse_period("1d") == "1d"
        assert parse_period("1m") == "1m"
        assert parse_period("5m") == "5m"
        assert parse_period("15m") == "15m"
        assert parse_period("30m") == "30m"
        assert parse_period("60m") == "60m"
        assert parse_period("1h") == "1h"
        assert parse_period("1w") == "1w"

    def test_uppercase(self) -> None:
        """大写转小写。"""
        assert parse_period("1D") == "1d"
        assert parse_period("60M") == "60m"

    def test_unknown_period(self) -> None:
        """未知周期去空格后返回。"""
        assert parse_period("2d") == "2d"

    def test_with_spaces(self) -> None:
        """带空格的周期。"""
        assert parse_period(" 1d ") == "1d"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# safe_float / safe_int 测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestSafeFloat:
    """safe_float 测试。"""

    def test_none(self) -> None:
        """None 返回默认值。"""
        assert safe_float(None) == 0.0

    def test_int(self) -> None:
        """int 转 float。"""
        assert safe_float(10) == 10.0

    def test_float(self) -> None:
        """float 直接返回。"""
        assert safe_float(10.5) == 10.5

    def test_str_valid(self) -> None:
        """有效字符串转 float。"""
        assert safe_float("10.5") == 10.5

    def test_str_invalid(self) -> None:
        """无效字符串返回默认值。"""
        assert safe_float("abc") == 0.0

    def test_custom_default(self) -> None:
        """自定义默认值。"""
        assert safe_float(None, default=-1.0) == -1.0
        assert safe_float("abc", default=-1.0) == -1.0


class TestSafeInt:
    """safe_int 测试。"""

    def test_none(self) -> None:
        """None 返回默认值。"""
        assert safe_int(None) == 0

    def test_int(self) -> None:
        """int 直接返回。"""
        assert safe_int(10) == 10

    def test_float(self) -> None:
        """float 转 int（截断）。"""
        assert safe_int(10.9) == 10

    def test_str_valid(self) -> None:
        """有效字符串转 int。"""
        assert safe_int("10") == 10

    def test_str_invalid(self) -> None:
        """无效字符串返回默认值。"""
        assert safe_int("abc") == 0

    def test_custom_default(self) -> None:
        """自定义默认值。"""
        assert safe_int(None, default=-1) == -1


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# clean_market_data 测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestCleanMarketData:
    """clean_market_data 测试。"""

    def test_standard_fields(self) -> None:
        """标准字段映射。"""
        data = {
            "open": 10.0,
            "high": 11.0,
            "low": 9.5,
            "close": 10.5,
            "volume": 1000000,
            "amount": 10500000,
        }
        cleaned = clean_market_data(data)
        assert cleaned["open"] == 10.0
        assert cleaned["high"] == 11.0
        assert cleaned["close"] == 10.5
        assert cleaned["volume"] == 1000000

    def test_last_price_mapping(self) -> None:
        """lastPrice 映射为 price。"""
        data = {"lastPrice": 15.5, "open": 10.0}
        cleaned = clean_market_data(data)
        assert cleaned["price"] == 15.5

    def test_pct_chg_mapping(self) -> None:
        """pctChg 映射为 pct_change。"""
        data = {"pctChg": 0.05}
        cleaned = clean_market_data(data)
        assert cleaned["pct_change"] == 0.05

    def test_extra_fields_preserved(self) -> None:
        """未映射字段保留。"""
        data = {"open": 10.0, "custom_field": "value"}
        cleaned = clean_market_data(data)
        assert cleaned["custom_field"] == "value"

    def test_empty_dict(self) -> None:
        """空字典返回空字典。"""
        assert clean_market_data({}) == {}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# timestamp_to_str 测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestTimestampToStr:
    """timestamp_to_str 测试。"""

    def test_int_timestamp(self) -> None:
        """int 时间戳转字符串。"""
        ts = 1704067200  # 2024-01-01 00:00:00 UTC
        result = timestamp_to_str(ts)
        assert isinstance(result, str)

    def test_string_input(self) -> None:
        """字符串输入直接返回。"""
        assert timestamp_to_str("2024-01-01") == "2024-01-01"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# _is_proxy_error / _proxy_env_summary / _format_external_data_error 测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestProxyErrorDetection:
    """代理错误检测测试。"""

    def test_proxy_error_keyword(self) -> None:
        """包含 proxy 关键字。"""
        assert _is_proxy_error(Exception("ProxyError: cannot connect")) is True

    def test_proxy_connect_error(self) -> None:
        """包含 cannot connect to proxy。"""
        assert _is_proxy_error(Exception("cannot connect to proxy")) is True

    def test_non_proxy_error(self) -> None:
        """非代理错误。"""
        assert _is_proxy_error(Exception("connection timeout")) is False

    def test_empty_error(self) -> None:
        """空异常。"""
        assert _is_proxy_error(Exception("")) is False

    def test_proxy_env_summary_no_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """无代理环境变量。"""
        for key in (
            "HTTP_PROXY",
            "HTTPS_PROXY",
            "ALL_PROXY",
            "NO_PROXY",
            "http_proxy",
            "https_proxy",
            "all_proxy",
            "no_proxy",
        ):
            monkeypatch.delenv(key, raising=False)
        assert _proxy_env_summary() == "no-proxy-env"

    def test_proxy_env_summary_with_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """有代理环境变量。"""
        for key in (
            "HTTP_PROXY",
            "HTTPS_PROXY",
            "ALL_PROXY",
            "NO_PROXY",
            "http_proxy",
            "https_proxy",
            "all_proxy",
            "no_proxy",
        ):
            monkeypatch.delenv(key, raising=False)
        monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:8080")
        result = _proxy_env_summary()
        assert "HTTP_PROXY=set" in result

    def test_format_error_non_proxy(self) -> None:
        """格式化非代理错误。"""
        msg = _format_external_data_error("akshare", "获取数据", ValueError("test error"))
        assert "akshare" in msg
        assert "获取数据" in msg
        assert "test error" in msg

    def test_format_error_proxy(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """格式化代理错误（含代理环境信息）。"""
        for key in (
            "HTTP_PROXY",
            "HTTPS_PROXY",
            "ALL_PROXY",
            "NO_PROXY",
            "http_proxy",
            "https_proxy",
            "all_proxy",
            "no_proxy",
        ):
            monkeypatch.delenv(key, raising=False)
        msg = _format_external_data_error("akshare", "获取数据", ConnectionError("ProxyError: refused"))
        assert "代理" in msg or "proxy" in msg.lower()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# to_ohlcv_dataframe 测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestToOhlcvDataframe:
    """to_ohlcv_dataframe 测试。"""

    def test_empty_input(self) -> None:
        """空输入返回空 DataFrame。"""
        df = to_ohlcv_dataframe([])
        assert df.empty

    def test_standard_bars(self) -> None:
        """标准 K 线数据。"""
        bars = [
            {"date": "2026-01-15", "open": 10.0, "high": 11.0, "low": 9.5, "close": 10.5, "volume": 1000},
            {"date": "2026-01-16", "open": 10.5, "high": 11.5, "low": 10.0, "close": 11.0, "volume": 2000},
        ]
        df = to_ohlcv_dataframe(bars)
        assert len(df) == 2
        assert list(df.columns) == ["date", "open", "high", "low", "close", "volume", "amount"]
        assert df.iloc[0]["close"] == 10.5
        assert df.iloc[1]["close"] == 11.0

    def test_amount_calculated_when_missing(self) -> None:
        """amount 缺失时由 close * volume 补充。"""
        bars = [
            {"date": "2026-01-15", "open": 10.0, "high": 11.0, "low": 9.5, "close": 10.0, "volume": 100},
        ]
        df = to_ohlcv_dataframe(bars)
        assert "amount" in df.columns
        assert df.iloc[0]["amount"] == pytest.approx(1000.0)

    def test_date_column_from_time(self) -> None:
        """time 列映射为 date 列。"""
        bars = [
            {"time": "2026-01-15", "open": 10.0, "high": 11.0, "low": 9.5, "close": 10.5, "volume": 1000},
        ]
        df = to_ohlcv_dataframe(bars)
        assert "date" in df.columns
        assert df.iloc[0]["date"] == "2026-01-15"

    def test_sorted_by_date(self) -> None:
        """按日期升序排列。"""
        bars = [
            {"date": "2026-01-16", "open": 11.0, "high": 12.0, "low": 10.5, "close": 11.5, "volume": 2000},
            {"date": "2026-01-15", "open": 10.0, "high": 11.0, "low": 9.5, "close": 10.5, "volume": 1000},
        ]
        df = to_ohlcv_dataframe(bars)
        assert df.iloc[0]["date"] == "2026-01-15"
        assert df.iloc[1]["date"] == "2026-01-16"

    def test_no_date_column(self) -> None:
        """无日期列返回空 DataFrame。"""
        bars = [
            {"open": 10.0, "high": 11.0, "low": 9.5, "close": 10.5, "volume": 1000},
        ]
        df = to_ohlcv_dataframe(bars)
        assert df.empty

    def test_drops_nan_rows(self) -> None:
        """NaN 行被剔除。"""
        bars = [
            {"date": "2026-01-15", "open": 10.0, "high": 11.0, "low": 9.5, "close": 10.5, "volume": 1000},
            {"date": "2026-01-16", "open": None, "high": 11.0, "low": 9.5, "close": 10.5, "volume": 1000},
        ]
        df = to_ohlcv_dataframe(bars)
        assert len(df) == 1


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# DataAPI 测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestDataAPIChain:
    """DataAPI 降级链构建测试。"""

    def test_default_chain_construction(self) -> None:
        """默认降级链构建。"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import _build_chain

        chain = _build_chain()
        # 至少有一个可用源（conftest mock 了 xtquant）
        assert isinstance(chain, list)

    def test_prefer_source_in_chain(self) -> None:
        """prefer_source 排在链首。"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import _SOURCE_AVAILABLE, _build_chain

        with patch.dict(
            _SOURCE_AVAILABLE,
            {
                "easy_xt": lambda: True,
                "xtquant": lambda: True,
                "akshare": lambda: True,
            },
        ):
            chain = _build_chain(prefer_source="akshare")
            assert chain[0] == "akshare"

    def test_prefer_source_unavailable_falls_back(self) -> None:
        """prefer_source 不可用时回退到默认链。"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import _SOURCE_AVAILABLE, _build_chain

        with patch.dict(
            _SOURCE_AVAILABLE,
            {
                "easy_xt": lambda: False,
                "xtquant": lambda: True,
                "akshare": lambda: True,
            },
        ):
            chain = _build_chain(prefer_source="easy_xt")
            # easy_xt 不可用，应被过滤掉
            assert "easy_xt" not in chain

    def test_dataapi_source_property(self) -> None:
        """DataAPI.source 返回当前主数据源。"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

        api = DataAPI()
        assert isinstance(api.source, str)

    def test_dataapi_prefer_source(self) -> None:
        """DataAPI 指定 prefer_source。"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import _SOURCE_AVAILABLE, DataAPI

        with patch.dict(
            _SOURCE_AVAILABLE,
            {
                "xtquant": lambda: True,
                "akshare": lambda: True,
            },
        ):
            api = DataAPI(prefer_source="akshare")
            assert api.source == "akshare"


class TestDataAPIExecuteChain:
    """DataAPI._execute_chain 降级逻辑测试。"""

    def test_first_source_success(self) -> None:
        """第一个源成功直接返回。"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

        api = DataAPI()
        api._chain = ["source_a", "source_b"]

        handler_a = MagicMock(return_value={"price": 10.0})
        handler_b = MagicMock(return_value={"price": 20.0})

        result = api._execute_chain(
            "test_method",
            {"source_a": handler_a, "source_b": handler_b},
        )
        assert result == {"price": 10.0}
        handler_a.assert_called_once()
        handler_b.assert_not_called()

    def test_first_source_fails_fallback(self) -> None:
        """第一个源失败降级到第二个。"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

        api = DataAPI()
        api._chain = ["source_a", "source_b"]

        handler_a = MagicMock(side_effect=Exception("connection error"))
        handler_b = MagicMock(return_value={"price": 20.0})

        result = api._execute_chain(
            "test_method",
            {"source_a": handler_a, "source_b": handler_b},
        )
        assert result == {"price": 20.0}
        handler_a.assert_called_once()
        handler_b.assert_called_once()

    def test_empty_result_triggers_fallback(self) -> None:
        """空结果触发降级。"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

        api = DataAPI()
        api._chain = ["source_a", "source_b"]

        handler_a = MagicMock(return_value={})
        handler_b = MagicMock(return_value={"price": 10.0})

        result = api._execute_chain(
            "test_method",
            {"source_a": handler_a, "source_b": handler_b},
        )
        assert result == {"price": 10.0}

    def test_none_result_triggers_fallback(self) -> None:
        """None 结果触发降级。"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

        api = DataAPI()
        api._chain = ["source_a", "source_b"]

        handler_a = MagicMock(return_value=None)
        handler_b = MagicMock(return_value=[{"data": 1}])

        result = api._execute_chain(
            "test_method",
            {"source_a": handler_a, "source_b": handler_b},
        )
        assert result == [{"data": 1}]

    def test_all_sources_fail_returns_fallback(self) -> None:
        """全部失败返回 empty_fallback。"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

        api = DataAPI()
        api._chain = ["source_a", "source_b"]

        handler_a = MagicMock(side_effect=Exception("error"))
        handler_b = MagicMock(side_effect=Exception("error"))

        result = api._execute_chain(
            "test_method",
            {"source_a": handler_a, "source_b": handler_b},
            empty_fallback={"default": True},
        )
        assert result == {"default": True}

    def test_all_sources_fail_raise_on_exhaust(self) -> None:
        """全部失败且 raise_on_exhaust=True 抛异常。"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

        api = DataAPI()
        api._chain = ["source_a"]

        handler_a = MagicMock(side_effect=ValueError("test error"))

        with pytest.raises(EasyXTDataError, match="获取数据失败"):
            api._execute_chain(
                "test_method",
                {"source_a": handler_a},
                error_msg="获取数据失败",
                raise_on_exhaust=True,
            )

    def test_no_handlers_for_chain(self) -> None:
        """链中无任何 handler 返回 fallback。"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

        api = DataAPI()
        api._chain = ["source_a", "source_b"]

        result = api._execute_chain(
            "test_method",
            {},  # 无 handler
            empty_fallback=[],
        )
        assert result == []


class TestDataAPIRealtimeQuote:
    """DataAPI.get_realtime_quote 测试。"""

    def test_returns_dict(self) -> None:
        """返回行情字典。"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

        api = DataAPI()
        api._chain = ["xtquant"]
        api._xtquant_realtime = MagicMock(
            return_value={
                "price": 10.5,
                "open": 10.0,
                "high": 11.0,
                "low": 9.5,
                "close": 10.5,
                "volume": 1000000,
            }
        )

        result = api.get_realtime_quote("000001.SZ")
        assert isinstance(result, dict)
        assert result.get("price") == 10.5

    def test_returns_empty_on_all_fail(self) -> None:
        """全部失败返回空字典。"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

        api = DataAPI()
        api._chain = ["xtquant"]
        api._xtquant_realtime = MagicMock(side_effect=Exception("error"))

        result = api.get_realtime_quote("000001.SZ")
        assert result == {}


class TestDataAPIKline:
    """DataAPI.get_kline 测试。"""

    def test_returns_list_of_dicts(self) -> None:
        """返回 K 线列表。"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

        api = DataAPI()
        api._chain = ["xtquant"]
        api._xtquant_kline = MagicMock(
            return_value=[
                {"date": "2026-01-15", "open": 10.0, "high": 11.0, "low": 9.5, "close": 10.5, "volume": 1000},
                {"date": "2026-01-16", "open": 10.5, "high": 11.5, "low": 10.0, "close": 11.0, "volume": 2000},
            ]
        )

        result = api.get_kline("000001.SZ", period="1d", count=2)
        assert len(result) == 2
        assert result[0]["close"] == 10.5
        assert result[1]["close"] == 11.0

    def test_empty_result_raises_on_exhaust(self) -> None:
        """K 线全部失败时抛 EasyXTDataError（raise_on_exhaust=True）。"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

        api = DataAPI()
        api._chain = ["xtquant"]
        api._xtquant_kline = MagicMock(side_effect=Exception("error"))

        with pytest.raises(EasyXTDataError):
            api.get_kline("000001.SZ", period="1d", count=10)


class TestDataAPIStockList:
    """DataAPI.get_stock_list 测试。"""

    def test_returns_list(self) -> None:
        """返回股票代码列表。"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

        api = DataAPI()
        api._chain = ["xtquant"]
        api._xtquant_stock_list = MagicMock(return_value=["000001.SZ", "600036.SH"])

        result = api.get_stock_list("SH")
        assert isinstance(result, list)
        assert "000001.SZ" in result or "600036.SH" in result

    def test_empty_on_fail(self) -> None:
        """全部失败返回空列表。"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

        api = DataAPI()
        api._chain = ["xtquant"]
        api._xtquant_stock_list = MagicMock(side_effect=Exception("error"))

        result = api.get_stock_list("SH")
        assert result == []


class TestDataAPIParseXtquantKline:
    """DataAPI._parse_xtquant_kline 测试。"""

    def test_empty_raw(self) -> None:
        """空数据返回空列表。"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

        api = DataAPI()
        assert api._parse_xtquant_kline(None, "000001.SZ", 100) == []
        assert api._parse_xtquant_kline({}, "000001.SZ", 100) == []

    def test_dataframe_format(self) -> None:
        """DataFrame 格式解析。"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

        api = DataAPI()
        df = pd.DataFrame(
            {
                "time": ["2026-01-15", "2026-01-16"],
                "open": [10.0, 10.5],
                "high": [11.0, 11.5],
                "low": [9.5, 10.0],
                "close": [10.5, 11.0],
                "volume": [1000, 2000],
                "amount": [10500, 22000],
            }
        )
        raw = {"000001.SZ": df}

        result = api._parse_xtquant_kline(raw, "000001.SZ", 100)
        assert len(result) == 2
        assert result[0]["close"] == 10.5
        assert result[1]["close"] == 11.0

    def test_dict_format(self) -> None:
        """字典格式解析（close/open/high/low 为列表）。"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

        api = DataAPI()
        raw = {
            "close": {"000001.SZ": [10.5, 11.0]},
            "time": {"000001.SZ": ["2026-01-15", "2026-01-16"]},
            "open": {"000001.SZ": [10.0, 10.5]},
            "high": {"000001.SZ": [11.0, 11.5]},
            "low": {"000001.SZ": [9.5, 10.0]},
            "volume": {"000001.SZ": [1000, 2000]},
            "amount": {"000001.SZ": [10500, 22000]},
        }

        result = api._parse_xtquant_kline(raw, "000001.SZ", 100)
        assert len(result) == 2
        assert result[0]["close"] == 10.5

    def test_count_limit(self) -> None:
        """count 限制返回条数。"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

        api = DataAPI()
        df = pd.DataFrame(
            {
                "time": ["2026-01-1" + str(i) for i in range(5)],
                "open": [10.0 + i for i in range(5)],
                "high": [11.0 + i for i in range(5)],
                "low": [9.5 + i for i in range(5)],
                "close": [10.5 + i for i in range(5)],
                "volume": [1000 * (i + 1) for i in range(5)],
                "amount": [10500 * (i + 1) for i in range(5)],
            }
        )
        raw = {"000001.SZ": df}

        result = api._parse_xtquant_kline(raw, "000001.SZ", 3)
        assert len(result) == 3

    def test_symbol_not_in_raw(self) -> None:
        """标的不在数据中返回空列表。"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

        api = DataAPI()
        raw = {"close": {"999999.SZ": [10.0]}}
        result = api._parse_xtquant_kline(raw, "000001.SZ", 100)
        assert result == []


class TestDataAPIFetchOhlcv:
    """DataAPI.fetch_ohlcv 测试。"""

    def test_stock_type(self) -> None:
        """stock 类型调用 get_kline。"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

        api = DataAPI()
        bars = [
            {"date": "2026-01-15", "open": 10.0, "high": 11.0, "low": 9.5, "close": 10.5, "volume": 1000},
        ]
        with patch.object(api, "get_kline", return_value=bars) as mock_kline:
            df = api.fetch_ohlcv("000001.SZ", asset_type="stock")
            assert not df.empty
            assert "close" in df.columns
            mock_kline.assert_called_once()

    def test_futures_type(self) -> None:
        """futures 类型调用 get_futures_kline。"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

        api = DataAPI()
        bars = [
            {"date": "2026-01-15", "open": 3500.0, "high": 3550.0, "low": 3480.0, "close": 3520.0, "volume": 5000},
        ]
        with patch.object(api, "get_futures_kline", return_value=bars) as mock_fut:
            df = api.fetch_ohlcv("IF2506", asset_type="futures")
            assert not df.empty
            mock_fut.assert_called_once()

    def test_options_type(self) -> None:
        """options 类型调用 get_option_kline。"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

        api = DataAPI()
        bars = [
            {"date": "2026-01-15", "open": 0.15, "high": 0.16, "low": 0.14, "close": 0.155, "volume": 500},
        ]
        with patch.object(api, "get_option_kline", return_value=bars) as mock_opt:
            df = api.fetch_ohlcv("10003720.SH", asset_type="options")
            assert not df.empty
            mock_opt.assert_called_once()

    def test_empty_bars_returns_empty_df(self) -> None:
        """空 K 线返回空 DataFrame。"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

        api = DataAPI()
        with patch.object(api, "get_kline", return_value=[]):
            df = api.fetch_ohlcv("000001.SZ", asset_type="stock")
            assert df.empty

    def test_exception_returns_empty_df(self) -> None:
        """异常时返回空 DataFrame。"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

        api = DataAPI()
        with patch.object(api, "get_kline", side_effect=Exception("error")):
            df = api.fetch_ohlcv("000001.SZ", asset_type="stock")
            assert df.empty


class TestDataAPIFuturesAndOptions:
    """DataAPI 期货/期权接口测试（委托 adapter，异常时返回空）。"""

    def test_get_futures_list_returns_list(self) -> None:
        """get_futures_list 返回列表。"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

        api = DataAPI()
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.easy_xt_adapter._futures.get_futures_list",
            return_value=[{"symbol": "IF2506"}],
        ):
            result = api.get_futures_list()
            assert isinstance(result, list)

    def test_get_futures_list_exception_returns_empty(self) -> None:
        """get_futures_list 异常返回空列表。"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

        api = DataAPI()
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.easy_xt_adapter._futures.get_futures_list",
            side_effect=ImportError("not available"),
        ):
            result = api.get_futures_list()
            assert result == []

    def test_get_option_underlying_list_returns_list(self) -> None:
        """get_option_underlying_list 返回列表。"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

        api = DataAPI()
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.easy_xt_adapter._options.get_option_underlying_list",
            return_value=[{"symbol": "510300.XSHG"}],
        ):
            result = api.get_option_underlying_list()
            assert isinstance(result, list)

    def test_get_option_list_with_dedate_filter(self) -> None:
        """get_option_list 带到期月过滤。"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

        api = DataAPI()
        all_options = [
            {"symbol": "10003720.SH", "expiry": "2026-03-15"},
            {"symbol": "10003721.SH", "expiry": "2026-06-15"},
        ]
        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.easy_xt_adapter._options.get_option_list",
            return_value=all_options,
        ):
            result = api.get_option_list(underlying="510300.XSHG", dedate="2026-03")
            assert len(result) == 1
            assert "2026-03" in result[0]["expiry"]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# InMemoryMarketDataRepository 测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestInMemoryMarketDataRepository:
    """InMemoryMarketDataRepository 测试。"""

    def test_save_assigns_id(self) -> None:
        """save 分配自增 ID。"""
        repo = InMemoryMarketDataRepository()
        md = MarketData(symbol="000001.SZ", close=10.0)
        saved = repo.save(md)
        assert saved.id is not None
        assert saved.id == 1

    def test_save_multiple_increments_id(self) -> None:
        """多次 save ID 递增。"""
        repo = InMemoryMarketDataRepository()
        md1 = repo.save(MarketData(symbol="000001.SZ"))
        md2 = repo.save(MarketData(symbol="600036.SH"))
        assert md1.id == 1
        assert md2.id == 2

    def test_save_preserves_existing_id(self) -> None:
        """已有 ID 的实体保留原 ID。"""
        repo = InMemoryMarketDataRepository()
        md = MarketData(id=100, symbol="000001.SZ")
        saved = repo.save(md)
        assert saved.id == 100

    def test_get_by_id_found(self) -> None:
        """根据 ID 查询（存在）。"""
        repo = InMemoryMarketDataRepository()
        saved = repo.save(MarketData(symbol="000001.SZ"))
        result = repo.get_by_id(saved.id)
        assert result is not None
        assert result.symbol == "000001.SZ"

    def test_get_by_id_not_found(self) -> None:
        """根据 ID 查询（不存在）。"""
        repo = InMemoryMarketDataRepository()
        assert repo.get_by_id(999) is None

    def test_get_by_symbol_date_found(self) -> None:
        """根据代码和日期查询（存在）。"""
        repo = InMemoryMarketDataRepository()
        repo.save(MarketData(symbol="000001.SZ", trade_date=date(2026, 1, 15), close=10.5))
        result = repo.get_by_symbol_date("000001.SZ", date(2026, 1, 15))
        assert result is not None
        assert result.close == 10.5

    def test_get_by_symbol_date_not_found(self) -> None:
        """根据代码和日期查询（不存在）。"""
        repo = InMemoryMarketDataRepository()
        assert repo.get_by_symbol_date("000001.SZ", date(2026, 1, 15)) is None

    def test_list_by_symbol(self) -> None:
        """根据代码列表查询。"""
        repo = InMemoryMarketDataRepository()
        repo.save(MarketData(symbol="000001.SZ", trade_date=date(2026, 1, 10), close=10.0))
        repo.save(MarketData(symbol="000001.SZ", trade_date=date(2026, 1, 15), close=11.0))
        repo.save(MarketData(symbol="600036.SH", trade_date=date(2026, 1, 15), close=35.0))

        result = repo.list_by_symbol("000001.SZ", date(2026, 1, 1), date(2026, 1, 31))
        assert len(result) == 2
        # 按日期升序
        assert result[0].trade_date == date(2026, 1, 10)
        assert result[1].trade_date == date(2026, 1, 15)

    def test_list_by_symbol_with_limit(self) -> None:
        """list_by_symbol 受 limit 限制。"""
        repo = InMemoryMarketDataRepository()
        for i in range(5):
            repo.save(
                MarketData(
                    symbol="000001.SZ",
                    trade_date=date(2026, 1, i + 1),
                    close=float(i),
                )
            )

        result = repo.list_by_symbol("000001.SZ", date(2026, 1, 1), date(2026, 1, 31), limit=3)
        assert len(result) == 3

    def test_list_by_symbol_date_range_filter(self) -> None:
        """list_by_symbol 日期范围过滤。"""
        repo = InMemoryMarketDataRepository()
        repo.save(MarketData(symbol="000001.SZ", trade_date=date(2025, 12, 31), close=9.0))
        repo.save(MarketData(symbol="000001.SZ", trade_date=date(2026, 1, 15), close=10.0))
        repo.save(MarketData(symbol="000001.SZ", trade_date=date(2026, 2, 15), close=11.0))

        result = repo.list_by_symbol("000001.SZ", date(2026, 1, 1), date(2026, 1, 31))
        assert len(result) == 1
        assert result[0].close == 10.0

    def test_list_by_date_range_all_symbols(self) -> None:
        """list_by_date_range 不指定 symbols 查全部。"""
        repo = InMemoryMarketDataRepository()
        repo.save(MarketData(symbol="000001.SZ", trade_date=date(2026, 1, 15), close=10.0))
        repo.save(MarketData(symbol="600036.SH", trade_date=date(2026, 1, 15), close=35.0))
        repo.save(MarketData(symbol="000001.SZ", trade_date=date(2026, 2, 15), close=11.0))

        result = repo.list_by_date_range(date(2026, 1, 1), date(2026, 1, 31))
        assert len(result) == 2

    def test_list_by_date_range_with_symbols(self) -> None:
        """list_by_date_range 指定 symbols 过滤。"""
        repo = InMemoryMarketDataRepository()
        repo.save(MarketData(symbol="000001.SZ", trade_date=date(2026, 1, 15), close=10.0))
        repo.save(MarketData(symbol="600036.SH", trade_date=date(2026, 1, 15), close=35.0))

        result = repo.list_by_date_range(
            date(2026, 1, 1),
            date(2026, 1, 31),
            symbols=["000001.SZ"],
        )
        assert len(result) == 1
        assert result[0].symbol == "000001.SZ"

    def test_list_by_date_range_sorted(self) -> None:
        """list_by_date_range 按 symbol+date 排序。"""
        repo = InMemoryMarketDataRepository()
        repo.save(MarketData(symbol="600036.SH", trade_date=date(2026, 1, 15), close=35.0))
        repo.save(MarketData(symbol="000001.SZ", trade_date=date(2026, 1, 15), close=10.0))
        repo.save(MarketData(symbol="000001.SZ", trade_date=date(2026, 1, 10), close=9.0))

        result = repo.list_by_date_range(date(2026, 1, 1), date(2026, 1, 31))
        assert result[0].symbol == "000001.SZ"
        assert result[0].trade_date == date(2026, 1, 10)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# InMemorySymbolRepository 测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestInMemorySymbolRepository:
    """InMemorySymbolRepository 测试。"""

    def test_save(self) -> None:
        """保存标的。"""
        repo = InMemorySymbolRepository()
        sym = Symbol(symbol="000001.SZ", name="平安银行")
        saved = repo.save(sym)
        assert saved.symbol == "000001.SZ"

    def test_get_by_symbol_found(self) -> None:
        """根据代码查询（存在）。"""
        repo = InMemorySymbolRepository()
        repo.save(Symbol(symbol="000001.SZ", name="平安银行"))
        result = repo.get_by_symbol("000001.SZ")
        assert result is not None
        assert result.name == "平安银行"

    def test_get_by_symbol_not_found(self) -> None:
        """根据代码查询（不存在）。"""
        repo = InMemorySymbolRepository()
        assert repo.get_by_symbol("999999.SZ") is None

    def test_list_all_no_filter(self) -> None:
        """list_all 无过滤。"""
        repo = InMemorySymbolRepository()
        repo.save(Symbol(symbol="000001.SZ", name="平安银行"))
        repo.save(Symbol(symbol="600036.SH", name="招商银行"))
        result = repo.list_all()
        assert len(result) == 2

    def test_list_all_by_asset_type(self) -> None:
        """list_all 按资产类型过滤。"""
        repo = InMemorySymbolRepository()
        repo.save(Symbol(symbol="000001.SZ", asset_type=AssetType.STOCK))
        repo.save(Symbol(symbol="IF2506", asset_type=AssetType.FUTURES))
        result = repo.list_all(asset_type="stock")
        assert len(result) == 1
        assert result[0].asset_type == AssetType.STOCK

    def test_list_all_by_active(self) -> None:
        """list_all 按活跃状态过滤。"""
        repo = InMemorySymbolRepository()
        repo.save(Symbol(symbol="000001.SZ", is_active=True))
        repo.save(Symbol(symbol="000033.SZ", is_active=False))
        result = repo.list_all(is_active=True)
        assert len(result) == 1
        assert result[0].is_active is True

    def test_list_all_with_limit(self) -> None:
        """list_all 受 limit 限制。"""
        repo = InMemorySymbolRepository()
        for i in range(5):
            repo.save(Symbol(symbol=f"00000{i}.SZ"))
        result = repo.list_all(limit=3)
        assert len(result) == 3

    def test_list_all_combined_filter(self) -> None:
        """list_all 组合过滤。"""
        repo = InMemorySymbolRepository()
        repo.save(Symbol(symbol="000001.SZ", asset_type=AssetType.STOCK, is_active=True))
        repo.save(Symbol(symbol="000002.SZ", asset_type=AssetType.STOCK, is_active=False))
        repo.save(Symbol(symbol="IF2506", asset_type=AssetType.FUTURES, is_active=True))
        result = repo.list_all(asset_type="stock", is_active=True)
        assert len(result) == 1
        assert result[0].symbol == "000001.SZ"
