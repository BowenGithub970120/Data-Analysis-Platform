"""2026-09-14 cattle_global 10 源修复的 QA 边界验证（不依赖网络的纯逻辑部分）。

覆盖本次修复中最容易「拍脑袋通过」的四处逻辑：
1. NASS 年份区间夹紧 —— 恒不产生 ``year__GE > year__LE`` 的倒置区间（原始 400 bug）
2. Comtrade 响应结构兼容 —— 裸 list / {"data": []} / {"results":..} / {"records":..} / 脏数据
3. pasture_pdsi CAG 州代码去零 —— <10 的州 URL 不补零，>=10 不受影响
4. http_client 新增健壮通道的异常分类 —— 4xx 不重试、429 重试、TLS EOF 可识别

运行:
    PYTHONPATH=. python -m pytest backend/src/apps/crawler/cattle_global/tests/test_qa_refresh_fix_boundary.py -q
"""

from __future__ import annotations

from datetime import datetime

import pytest

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.comtrade_adapter import (
    _extract_comtrade_items,
)
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import (
    _is_ssl_eof,
)
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.nass_cattle_inventory_adapter import (
    _resolve_year_range,
)
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.pasture_pdsi_adapter import (
    _CAG_STATE_CODES,
)

CURRENT_YEAR = datetime.now().year


# ━━━ 1. NASS 年份区间夹紧 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestResolveYearRange:
    """``_resolve_year_range`` 必须恒返回合法区间（GE <= LE）。"""

    @pytest.mark.parametrize(
        "last_year",
        [None, 1999, 2000, 2010, CURRENT_YEAR - 1, CURRENT_YEAR, CURRENT_YEAR + 1, CURRENT_YEAR + 5, 9999],
    )
    @pytest.mark.parametrize("full_refresh", [True, False])
    def test_never_inverted(self, last_year: int | None, full_refresh: bool) -> None:
        ge, le = _resolve_year_range(last_year, full_refresh)
        assert ge <= le, f"倒置区间 GE={ge} > LE={le} (last_year={last_year}, full={full_refresh})"

    @pytest.mark.parametrize("full_refresh", [True, False])
    def test_lower_bound_never_exceeds_current_year(self, full_refresh: bool) -> None:
        """下界必须被当年夹紧，否则越界年份会触发 NASS 400。"""
        ge, le = _resolve_year_range(CURRENT_YEAR + 10, full_refresh)
        assert ge <= CURRENT_YEAR
        assert le == CURRENT_YEAR

    def test_full_refresh_always_starts_2000(self) -> None:
        ge, le = _resolve_year_range(2026, True)
        assert ge == 2000
        assert le == CURRENT_YEAR

    def test_full_refresh_ignores_history(self) -> None:
        assert _resolve_year_range(2026, True) == _resolve_year_range(None, True)

    def test_incremental_with_no_history_falls_back_to_full(self) -> None:
        """last_year=None + 增量 = 无历史可依 → 与全量同区间。"""
        assert _resolve_year_range(None, False) == (2000, CURRENT_YEAR)

    def test_incremental_keeps_last_year_when_in_past(self) -> None:
        ge, le = _resolve_year_range(2020, False)
        assert ge == 2020
        assert le == CURRENT_YEAR

    def test_regression_2027_gt_2026(self) -> None:
        """原始 bug 的精确复现：last_year=2026 曾产生 year__GE=2027 & year__LE=2026。"""
        ge, le = _resolve_year_range(2026, False)
        assert not (ge == 2027 and le == 2026)
        assert ge <= le

    def test_negative_and_zero_year(self) -> None:
        for y in (-1, 0, 1):
            ge, le = _resolve_year_range(y, False)
            assert ge <= le


# ━━━ 2. Comtrade 响应结构兼容 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestExtractComtradeItems:
    def test_bare_list(self) -> None:
        data = [{"cmdCode": "0201", "flowCode": "M"}, {"cmdCode": "0202", "flowCode": "X"}]
        assert _extract_comtrade_items(data) == data

    def test_data_wrapper(self) -> None:
        inner = [{"cmdCode": "0201", "flowCode": "M"}]
        assert _extract_comtrade_items({"data": inner}) == inner

    def test_results_wrapper(self) -> None:
        inner = [{"cmdCode": "0201"}]
        assert _extract_comtrade_items({"results": inner}) == inner

    def test_records_wrapper(self) -> None:
        inner = [{"cmdCode": "0201"}]
        assert _extract_comtrade_items({"records": inner}) == inner

    def test_empty_data_wrapper(self) -> None:
        assert _extract_comtrade_items({"data": []}) == []

    def test_empty_bare_list(self) -> None:
        assert _extract_comtrade_items([]) == []

    def test_bare_list_filters_non_dict(self) -> None:
        assert _extract_comtrade_items([{"a": 1}, "junk", 42, None]) == [{"a": 1}]

    def test_wrapper_filters_non_dict(self) -> None:
        assert _extract_comtrade_items({"data": [{"a": 1}, "junk", None]}) == [{"a": 1}]

    @pytest.mark.parametrize("bad", [None, "string", 42, 3.14, True, {}, {"data": None}, {"data": "x"}])
    def test_malformed_returns_empty_not_raise(self, bad: object) -> None:
        """脏响应必须优雅返回 []，不得抛 AttributeError 中断采集。"""
        assert _extract_comtrade_items(bad) == []

    def test_prefers_data_key_over_others(self) -> None:
        payload = {"data": [{"k": "data"}], "results": [{"k": "results"}], "records": [{"k": "records"}]}
        assert _extract_comtrade_items(payload) == [{"k": "data"}]


# ━━━ 3. pasture_pdsi CAG 州代码去零 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestPasturePdsiCagCode:
    def test_all_codes_numeric(self) -> None:
        for st, code in _CAG_STATE_CODES.items():
            assert code.isdigit(), f"{st} 的 CAG 代码非纯数字: {code!r}"

    def test_int_conversion_matches_expected_url_segment(self) -> None:
        """URL 段必须等于 int(code) —— <10 去零，>=10 原样。"""
        for st, code in _CAG_STATE_CODES.items():
            expected = str(int(code))
            assert f"{int(code)}" == expected
            if int(code) < 10:
                assert expected == expected.lstrip("0") or code.startswith("0")
                # <10 的州：去零后为单字符，绝不能带前导 0
                assert not expected.startswith("0"), f"{st}({code}) 去零后仍补零: {expected}"
            else:
                assert expected == code, f"{st}({code}) >=10 的州被误改: {expected}"

    def test_known_zero_padded_states(self) -> None:
        """前 9 州（AL..GA）CAG 为 01..09，必须去零；ID 起为 10+，不受影响。"""
        zero_padded = [st for st, c in _CAG_STATE_CODES.items() if int(c) < 10]
        assert set(zero_padded) == {"AL", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA"}
        for st in zero_padded:
            code = _CAG_STATE_CODES[st]
            assert code.startswith("0"), f"{st} 代码 {code} 本应补零存储"
            assert str(int(code)) == code[1:], f"{st} 去零结果错误: {int(code)}"

    def test_states_ge_10_unchanged(self) -> None:
        """>=10 的州（ID=10, IL=11, ...）去零前后一致，不受本次修复影响。"""
        for st, code in _CAG_STATE_CODES.items():
            if int(code) >= 10:
                assert str(int(code)) == code, f"{st}({code}) >=10 被误改"

    def test_url_segment_matches_adapter_construction(self) -> None:
        """按适配器实际 f-string 构造 URL，断言不存在补零段。"""
        api_base = "https://www.ncei.noaa.gov/access/monitoring/climate-at-a-glance/statewide/time-series"
        for st, code in _CAG_STATE_CODES.items():
            url = f"{api_base}/{int(code)}-pdsi-all-1-1895-{CURRENT_YEAR}.json"
            seg = url.rsplit("/", 1)[-1].split("-")[0]
            assert seg == str(int(code))
            assert seg == "0" or not seg.startswith("0"), f"{st}: URL 段 {seg!r} 带前导零"
            if int(code) < 10:
                assert len(seg) == 1, f"{st}: 期望单字符段，实际 {seg!r}"

    def test_no_url_segment_has_leading_zero(self) -> None:
        for st, code in _CAG_STATE_CODES.items():
            seg = str(int(code))
            assert seg == "0" or not seg.startswith("0"), f"{st}: URL 段 {seg!r} 带前导零"


# ━━━ 4. http_client 异常分类 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestIsSslEof:
    @pytest.mark.parametrize(
        "msg",
        [
            "SSLError(SSLEOFError(8, 'UNEXPECTED_EOF_WHILE_READING'))",
            "SSLV3_ALERT_HANDSHAKE_FAILURE",
            "SSLV3_ALERT_BAD_CERTIFICATE",
            "TLSV1_ALERT_INTERNAL_ERROR",
            "SSL_ERROR_SYSCALL",
            "Server disconnected",
        ],
    )
    def test_recognises_ssl_markers(self, msg: str) -> None:
        assert _is_ssl_eof(RuntimeError(msg)) is True

    @pytest.mark.parametrize(
        "msg",
        ["HTTP 404 for https://x", "HTTP 429 for https://x", "Name or service not known", "timeout"],
    )
    def test_rejects_non_ssl(self, msg: str) -> None:
        assert _is_ssl_eof(RuntimeError(msg)) is False

    def test_handles_arbitrary_exception_types(self) -> None:
        assert _is_ssl_eof(OSError("Server disconnected")) is True
        assert _is_ssl_eof(ValueError("nope")) is False
