#!/usr/bin/env python
"""Generate the full test_services_sktime_boost.py"""

from pathlib import Path

output_path = str(Path(__file__).resolve().parent / "test_services_sktime_boost.py")

content = r'''
"""
sktime services module - 全面单元测试
==============================================
覆盖: utils, registry, forecast, backtest, recommend,
       analyze, result, export, impulse 共 9 个模块。
"""
import csv, io, json, math, os, pickle, uuid
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, PropertyMock, mock_open, patch
import pandas as pd
import pytest


# ============================================================
# 1. SktimeUtilsService (utils.py)
# ============================================================

class TestSktimeUtilsServiceBuildSeries:
    def test_build_series_basic(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        result = svc.build_series(["2023-01-01","2023-02-01","2023-03-01","2023-04-01"],[100.0,110.0,120.0,130.0],"M")
        assert isinstance(result, pd.Series)
        assert len(result) == 4

    def test_build_series_length_mismatch(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        with pytest.raises(ValueError, match="不一致"):
            svc.build_series(["2023-01-01"],[100.0,110.0],"M")

    def test_build_series_too_few(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        with pytest.raises(ValueError, match="至少需要 3"):
            svc.build_series(["2023-01-01","2023-02-01"],[100.0,110.0],"M")

    def test_build_series_sorts(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        result = svc.build_series(["2023-04-01","2023-01-01","2023-02-01"],[130.0,100.0,110.0],"M")
        assert result.iloc[0] == 100.0

    def test_build_series_quarterly(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        result = svc.build_series(["2023-01-01","2023-04-01","2023-07-01"],[10.0,20.0,30.0],"Q")
        assert len(result) == 3

    def test_build_series_daily(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        result = svc.build_series(["2023-01-01","2023-01-02","2023-01-03"],[1.0,2.0,3.0],"D")
        assert len(result) == 3


class TestSktimeUtilsServiceBuildExogenous:
    def test_exog_none(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        assert svc.build_exogenous(None, []) is None

    def test_exog_empty(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        assert svc.build_exogenous([], []) is None

    def test_exog_with_timestamp_col(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        rows = [{"timestamp":"2023-01-01","a":1.0},{"timestamp":"2023-02-01","a":2.0},{"timestamp":"2023-03-01","a":3.0}]
        idx = pd.PeriodIndex(["2023-01","2023-02","2023-03"],freq="M")
        result = svc.build_exogenous(rows, idx)
        assert result is not None
        assert "a" in result.columns
        assert "timestamp" not in result.columns

    def test_exog_no_timestamp(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        rows = [{"a":1.0,"b":2.0},{"a":3.0,"b":4.0}]
        idx = pd.PeriodIndex(["2023-01","2023-02"],freq="M")
        result = svc.build_exogenous(rows, idx)
        assert result is not None

    def test_exog_non_numeric_raises(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        rows = [{"timestamp":"2023-01-01","a":"abc"},{"timestamp":"2023-02-01","a":"def"}]
        idx = pd.PeriodIndex(["2023-01","2023-02"],freq="M")
        with pytest.raises(ValueError, match="数值"):
            svc.build_exogenous(rows, idx)


class TestSktimeUtilsServiceBuildFutureExog:
    def test_future_exog_none(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        assert svc.build_future_exogenous(None,3,"M",None) is None

    def test_future_exog_insufficient(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        with pytest.raises(ValueError, match="不足"):
            svc.build_future_exogenous([{"a":1.0}],3,"M",None)

    def test_future_exog_trims(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        rows = [{"a":1.0},{"a":2.0},{"a":3.0},{"a":4.0},{"a":5.0}]
        result = svc.build_future_exogenous(rows,3,"M",None)
        assert result is not None
        assert len(result) == 3

    def test_future_exog_missing_cols(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        rows = [{"a":1.0},{"a":2.0},{"a":3.0},{"a":4.0}]
        with pytest.raises(ValueError, match="缺少"):
            svc.build_future_exogenous(rows,3,"M",None,expected_columns=["required_col"])


class TestSktimeUtilsServiceValidateExog:
    def test_no_numeric_raises(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        with pytest.raises(ValueError, match="数值"):
            svc._validate_exogenous_frame(pd.DataFrame({"n":["a","b"]}))

    def test_with_numeric_passes(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        svc._validate_exogenous_frame(pd.DataFrame({"v":[1.0,2.0]}))

    def test_missing_expected(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        with pytest.raises(ValueError, match="缺少"):
            svc._validate_exogenous_frame(pd.DataFrame({"v":[1.0]}),expected_columns=["x"])


class TestSktimeUtilsServiceFillMissing:
    def test_ffill(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        idx = pd.PeriodIndex(["2023-01","2023-02","2023-03","2023-04"],freq="M")
        s = pd.Series([100.0,None,None,130.0],index=idx)
        r = svc.fill_missing(s,"ffill")
        assert r.iloc[1]==100.0

    def test_bfill(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        idx = pd.PeriodIndex(["2023-01","2023-02","2023-03","2023-04"],freq="M")
        s = pd.Series([None,None,120.0,130.0],index=idx)
        r = svc.fill_missing(s,"bfill")
        assert r.iloc[0]==120.0

    def test_zero_fill(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        idx = pd.PeriodIndex(["2023-01","2023-02","2023-03"],freq="M")
        r = svc.fill_missing(pd.Series([100.0,None,120.0],index=idx),"zero")
        assert r.iloc[1]==0.0

    def test_default_interpolate(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        idx = pd.PeriodIndex(["2023-01","2023-02","2023-03","2023-04"],freq="M")
        r = svc.fill_missing(pd.Series([100.0,None,None,130.0],index=idx),"other")
        assert pd.notna(r.iloc[1])


class TestSktimeUtilsServiceRunAdf:
    @patch("statsmodels.tsa.stattools.adfuller")
    def test_adf_basic(self, m):
        from backend.services.market_sktime.utils import SktimeUtilsService
        m.return_value=(-3.5,0.01,1,10,{},0.0)
        svc = SktimeUtilsService()
        idx = pd.PeriodIndex(["2023-01","2023-02","2023-03","2023-04","2023-05"],freq="M")
        s = pd.Series([100.0,110.0,120.0,130.0,140.0],index=idx)
        stat, pv = svc.run_adf(s)
        assert stat==-3.5 and pv==0.01

    @patch("statsmodels.tsa.stattools.adfuller")
    def test_adf_short(self, m):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        idx = pd.PeriodIndex(["2023-01","2023-02"],freq="M")
        stat, pv = svc.run_adf(pd.Series([100.0,110.0],index=idx))
        assert stat is None and pv is None
        m.assert_not_called()


class TestSktimeUtilsServiceRecommendations:
    def test_small_sample(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        r = svc.build_recommendations({"sample_size":10,"is_stationary":True,"mean":100.0,"std":10.0},0)
        assert any("不足" in x for x in r)

    def test_non_stationary(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        r = svc.build_recommendations({"sample_size":30,"is_stationary":False,"mean":100.0,"std":10.0},0)
        assert any("非平稳" in x for x in r)

    def test_seasonal_hint(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        r = svc.build_recommendations({"sample_size":30,"is_stationary":True,"mean":100.0,"std":10.0},0)
        assert any("SARIMA" in x for x in r)

    def test_high_volatility(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        r = svc.build_recommendations({"sample_size":30,"is_stationary":True,"mean":100.0,"std":30.0},0)
        assert any("波动率较高" in x for x in r)

    def test_stable_fallback(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        r = svc.build_recommendations({"sample_size":50,"is_stationary":True,"mean":100.0,"std":5.0},1)
        assert any("表现稳定" in x for x in r)

    def test_differenced(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        r = svc.build_recommendations({"sample_size":30,"is_stationary":False,"mean":100.0,"std":10.0},1)
        assert any("非平稳" in x for x in r)


class TestSktimeUtilsServiceSeriesToPoints:
    def test_basic(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        idx = pd.PeriodIndex(["2023-01","2023-02","2023-03"],freq="M")
        pts = svc.series_to_points(pd.Series([100.0,110.0,120.0],index=idx))
        assert len(pts)==3 and pts[0]["value"]==100.0

    def test_with_nan(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        idx = pd.PeriodIndex(["2023-01","2023-02"],freq="M")
        pts = svc.series_to_points(pd.Series([100.0,None],index=idx))
        assert pts[1]["value"] is None


class TestSktimeUtilsServiceIntervalToPoints:
    def test_basic(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        iv = pd.DataFrame({"lower_0.05":[95.0,100.0],"upper_0.95":[115.0,120.0]})
        idx = pd.PeriodIndex(["2023-01","2023-02"],freq="M")
        pts = svc.interval_to_points(iv,idx)
        assert pts[0]["lower"]==95.0 and pts[0]["upper"]==115.0

    def test_no_lower_upper_cols(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        iv = pd.DataFrame({"col_a":[10.0,20.0],"col_b":[30.0,40.0]})
        idx = pd.PeriodIndex(["2023-01","2023-02"],freq="M")
        pts = svc.interval_to_points(iv,idx)
        assert pts[0]["lower"]==10.0 and pts[0]["upper"]==30.0


class TestSktimeUtilsServiceSlugify:
    def test_basic(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        assert svc.slugify("Hello World")=="hello_world"

    def test_special_chars(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        assert svc.slugify("Test!@#Name")=="test_name"

    def test_empty(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        assert svc.slugify("")=="export"

    def test_no_double_underscore(self):
        from backend.services.market_sktime.utils import SktimeUtilsService
        svc = SktimeUtilsService()
        assert "__" not in svc.slugify("a!@b")
'''

# Append more content in part 2...
lines = content.strip().splitlines()
print(f"Part 1: {len(lines)} lines")

with open(output_path, "w", encoding="utf-8") as f:
    f.write(content)
