"""
测试 backend.src.shared.common.quant_source — 量化数据源标准化
"""

from __future__ import annotations

from backend.src.shared.common.quant_source import (
    normalize_backtest_source,
    normalize_quant_source,
)


class TestNormalizeQuantSource:
    def test_empty_string_defaults_to_akshare(self):
        assert normalize_quant_source("") == "akshare"

    def test_none_defaults_to_akshare(self):
        assert normalize_quant_source(None) == "akshare"

    def test_auto_defaults_to_akshare(self):
        assert normalize_quant_source("auto") == "akshare"

    def test_market_defaults_to_akshare(self):
        assert normalize_quant_source("market") == "akshare"

    def test_akshare_passthrough(self):
        assert normalize_quant_source("akshare") == "akshare"

    def test_upper_cased(self):
        assert normalize_quant_source("AKSHARE") == "akshare"

    def test_xtquant_passthrough(self):
        assert normalize_quant_source("xtquant") == "xtquant"

    def test_qmt_maps_to_xtquant(self):
        assert normalize_quant_source("qmt") == "xtquant"

    def test_xqshare_passthrough(self):
        assert normalize_quant_source("xqshare") == "xqshare"

    def test_tushare_passthrough(self):
        assert normalize_quant_source("tushare") == "tushare"

    def test_csv_denied_by_default(self):
        assert normalize_quant_source("csv") == "akshare"

    def test_csv_allowed(self):
        assert normalize_quant_source("csv", allow_csv=True) == "csv"

    def test_csv_allowed_with_whitespace(self):
        assert normalize_quant_source(" csv ", allow_csv=True) == "csv"

    def test_csv_allowed_empty_passthrough(self):
        assert normalize_quant_source("", allow_csv=True) == "akshare"

    def test_unknown_falls_back(self):
        assert normalize_quant_source("unknown_source") == "akshare"

    def test_mixed_case_known(self):
        assert normalize_quant_source("XqShare") == "xqshare"


class TestNormalizeBacktestSource:
    def test_csv_allowed(self):
        assert normalize_backtest_source("csv") == "csv"

    def test_regular_source(self):
        assert normalize_backtest_source("akshare") == "akshare"

    def test_qmt(self):
        assert normalize_backtest_source("qmt") == "xtquant"
