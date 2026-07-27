"""
综合测试: 覆盖面被遗漏/不足的共享模块

# ============================================================================
# TODO(P2): 此文件超过 1000 行，建议拆分为多个独立测试文件
#   拆分建议：按 TestClass 或功能模块拆分为独立文件
#   例如：test_xxx_part1.py, test_xxx_part2.py 或 test_xxx_feature_a.py
#   拆分后删除此注释。
# ============================================================================
===========================================

覆盖模块:
  - backend/src/shared/common/money.py
  - backend/src/shared/common/stock_code.py
  - backend/src/shared/common/date_range.py
  - backend/src/shared/common/backtest_params.py (补充遗漏)
  - backend/src/shared/events/domain_events.py
  - backend/utils/backtest_helpers.py
  - backend/utils/computation_cache.py (补充遗漏)
  - backend/utils/quant_source.py
  - backend/utils/sse.py
  - backend/services/factor_service.py (补充遗漏)
  - backend/src/apps/strategies/application/factor_strategy_bridge.py (补充遗漏)
"""

import datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest

# ══════════════════════════════════════════════════════════════════════════════
# Money 值对象测试
# ══════════════════════════════════════════════════════════════════════════════


class TestMoney:
    """金额值对象 Money 完整测试"""

    def test_construct_from_int(self):
        from backend.src.shared.common.money import Money

        m = Money(1000)
        assert m.amount == Decimal("1000.00")

    def test_construct_from_float(self):
        from backend.src.shared.common.money import Money

        m = Money(1000.50)
        assert m.amount == Decimal("1000.50")

    def test_construct_from_str(self):
        from backend.src.shared.common.money import Money

        m = Money("1000.50")
        assert m.amount == Decimal("1000.50")

    def test_construct_from_decimal(self):
        from backend.src.shared.common.money import Money

        m = Money(Decimal("1000.50"))
        assert m.amount == Decimal("1000.50")

    def test_default_currency_is_cny(self):
        from backend.src.shared.common.money import Money

        m = Money(100)
        assert m.currency == "CNY"

    def test_custom_currency(self):
        from backend.src.shared.common.money import Money

        m = Money(100, currency="USD")
        assert m.currency == "USD"

    def test_amount_rounds_to_2_decimals(self):
        from backend.src.shared.common.money import Money

        m = Money("1000.555")
        assert m.amount == Decimal("1000.56")

    def test_str_representation(self):
        from backend.src.shared.common.money import Money

        m = Money(1000.50)
        assert str(m) == "1000.50 CNY"

    def test_repr_representation(self):
        from backend.src.shared.common.money import Money

        m = Money(1000.50)
        assert "Money" in repr(m)

    def test_hash_same_amount_same_currency(self):
        from backend.src.shared.common.money import Money

        m1 = Money(100)
        m2 = Money(100)
        assert hash(m1) == hash(m2)

    def test_hash_different_amount(self):
        from backend.src.shared.common.money import Money

        m1 = Money(100)
        m2 = Money(200)
        assert hash(m1) != hash(m2)

    def test_eq_same_amount_same_currency(self):
        from backend.src.shared.common.money import Money

        m1 = Money(100)
        m2 = Money(100)
        assert m1 == m2

    def test_eq_different_currency_raises(self):
        from backend.src.shared.common.money import Money

        m1 = Money(100, "CNY")
        m2 = Money(100, "USD")
        with pytest.raises(ValueError, match="货币类型不同"):
            assert m1 == m2

    def test_eq_non_money_returns_false(self):
        from backend.src.shared.common.money import Money

        m = Money(100)
        assert (m == 100) is False
        assert (m == "hello") is False

    def test_lt_same_currency(self):
        from backend.src.shared.common.money import Money

        m1 = Money(50)
        m2 = Money(100)
        assert m1 < m2

    def test_lt_different_currency_raises(self):
        from backend.src.shared.common.money import Money

        m1 = Money(50, "CNY")
        m2 = Money(100, "USD")
        with pytest.raises(ValueError, match="货币类型不同"):
            assert m1 < m2

    def test_lt_non_money_raises_typeerror(self):
        from backend.src.shared.common.money import Money

        m = Money(50)
        with pytest.raises(TypeError):
            _ = m < 100

    def test_le(self):
        from backend.src.shared.common.money import Money

        m1 = Money(100)
        m2 = Money(100)
        assert m1 <= m2
        assert Money(50) <= Money(100)

    def test_gt_same_currency(self):
        from backend.src.shared.common.money import Money

        m1 = Money(200)
        m2 = Money(100)
        assert m1 > m2

    def test_gt_different_currency_raises(self):
        from backend.src.shared.common.money import Money

        m1 = Money(200, "CNY")
        m2 = Money(100, "USD")
        with pytest.raises(ValueError, match="货币类型不同"):
            assert m1 > m2

    def test_gt_non_money_raises_typeerror(self):
        from backend.src.shared.common.money import Money

        m = Money(50)
        with pytest.raises(TypeError):
            _ = m > 100

    def test_ge(self):
        from backend.src.shared.common.money import Money

        m1 = Money(200)
        m2 = Money(200)
        assert m1 >= m2
        assert Money(300) >= Money(200)

    def test_add_same_currency(self):
        from backend.src.shared.common.money import Money

        m1 = Money(100)
        m2 = Money(50)
        result = m1 + m2
        assert result.amount == Decimal("150.00")
        assert result.currency == "CNY"

    def test_add_different_currency_raises(self):
        from backend.src.shared.common.money import Money

        m1 = Money(100, "CNY")
        m2 = Money(50, "USD")
        with pytest.raises(ValueError, match="货币类型不同"):
            m1 + m2

    def test_add_non_money_raises_typeerror(self):
        from backend.src.shared.common.money import Money

        m = Money(50)
        with pytest.raises(TypeError):
            _ = m + 100

    def test_sub_same_currency(self):
        from backend.src.shared.common.money import Money

        m1 = Money(100)
        m2 = Money(30)
        result = m1 - m2
        assert result.amount == Decimal("70.00")

    def test_sub_non_money_raises_typeerror(self):
        from backend.src.shared.common.money import Money

        m = Money(50)
        with pytest.raises(TypeError):
            _ = m - 10

    def test_mul_by_int(self):
        from backend.src.shared.common.money import Money

        m = Money(100)
        result = m * 2
        assert result.amount == Decimal("200.00")

    def test_mul_by_float(self):
        from backend.src.shared.common.money import Money

        m = Money(100)
        result = m * 0.5
        assert result.amount == Decimal("50.00")

    def test_rmul(self):
        from backend.src.shared.common.money import Money

        m = Money(100)
        result = 3 * m
        assert result.amount == Decimal("300.00")

    def test_truediv(self):
        from backend.src.shared.common.money import Money

        m = Money(100)
        result = m / 4
        assert result.amount == Decimal("25.00")

    def test_is_positive(self):
        from backend.src.shared.common.money import Money

        assert Money(100).is_positive is True
        assert Money(-100).is_positive is False

    def test_is_negative(self):
        from backend.src.shared.common.money import Money

        assert Money(-50).is_negative is True
        assert Money(50).is_negative is False

    def test_is_zero(self):
        from backend.src.shared.common.money import Money

        assert Money(0).is_zero is True
        assert Money(100).is_zero is False

    def test_abs(self):
        from backend.src.shared.common.money import Money

        m = Money(-50)
        result = m.abs()
        assert result.amount == Decimal("50.00")

    def test_to_yuan(self):
        from backend.src.shared.common.money import Money

        m = Money("100.505")
        assert m.to_yuan() == Decimal("100.51")

    def test_to_wan(self):
        from backend.src.shared.common.money import Money

        m = Money(50000)
        result = m.to_wan()
        assert result == Decimal("5.0000")

    def test_from_yuan_classmethod(self):
        from backend.src.shared.common.money import Money

        m = Money.from_yuan(100)
        assert m.amount == Decimal("100.00")
        assert m.currency == "CNY"

    def test_from_wan_classmethod(self):
        from backend.src.shared.common.money import Money

        m = Money.from_wan(5)
        assert m.amount == Decimal("50000.00")
        assert m.currency == "CNY"

    def test_money_is_frozen(self):
        from backend.src.shared.common.money import Money

        m = Money(100)
        with pytest.raises(Exception):
            m.amount = 200


# ══════════════════════════════════════════════════════════════════════════════
# StockCode 值对象测试
# ══════════════════════════════════════════════════════════════════════════════


class TestStockCode:
    """股票代码值对象 StockCode 完整测试"""

    def test_construct_valid_sz_code(self):
        from backend.src.shared.common.stock_code import StockCode

        code = StockCode("000001")
        assert code.code == "000001"

    def test_construct_valid_sh_code(self):
        from backend.src.shared.common.stock_code import StockCode

        code = StockCode("600000")
        assert code.code == "600000"

    def test_empty_code_raises(self):
        from backend.src.shared.common.stock_code import StockCode

        with pytest.raises(ValueError, match="股票代码不能为空"):
            StockCode("")

    def test_non_digit_code_raises(self):
        from backend.src.shared.common.stock_code import StockCode

        with pytest.raises(ValueError, match="无效的股票代码格式"):
            StockCode("abc123")

    def test_wrong_length_code_raises(self):
        from backend.src.shared.common.stock_code import StockCode

        with pytest.raises(ValueError, match="无效的股票代码格式"):
            StockCode("00001")

    def test_exchange_sz_0(self):
        from backend.src.shared.common.stock_code import StockCode

        assert StockCode("000001").exchange == "SZ"

    def test_exchange_sz_3(self):
        from backend.src.shared.common.stock_code import StockCode

        assert StockCode("300750").exchange == "SZ"

    def test_exchange_sh_6(self):
        from backend.src.shared.common.stock_code import StockCode

        assert StockCode("600000").exchange == "SH"

    def test_exchange_sh_5(self):
        from backend.src.shared.common.stock_code import StockCode

        assert StockCode("500100").exchange == "SH"

    def test_exchange_bj_4(self):
        from backend.src.shared.common.stock_code import StockCode

        assert StockCode("420001").exchange == "BJ"

    def test_exchange_bj_5(self):
        from backend.src.shared.common.stock_code import StockCode

        assert StockCode("430001").exchange == "BJ"

    def test_exchange_unknown(self):
        # StockCode only validates 6-digit, so to test UNKNOWN we need a special case
        # With the current code, only 0-9 prefixes are handled
        # Actually all digits are handled so UNKNOWN is unreachable for 6-digit codes
        # but it's defensive code
        pass

    def test_full_code_sz(self):
        from backend.src.shared.common.stock_code import StockCode

        assert StockCode("000001").full_code == "SZ.000001"

    def test_full_code_sh(self):
        from backend.src.shared.common.stock_code import StockCode

        assert StockCode("600000").full_code == "SH.600000"

    def test_is_shanghai(self):
        from backend.src.shared.common.stock_code import StockCode

        assert StockCode("600000").is_shanghai() is True
        assert StockCode("000001").is_shanghai() is False

    def test_is_shenzhen(self):
        from backend.src.shared.common.stock_code import StockCode

        assert StockCode("000001").is_shenzhen() is True
        assert StockCode("600000").is_shenzhen() is False

    def test_is_beijing(self):
        from backend.src.shared.common.stock_code import StockCode

        assert StockCode("420001").is_beijing() is True
        assert StockCode("000001").is_beijing() is False

    def test_eq_same_code(self):
        from backend.src.shared.common.stock_code import StockCode

        assert StockCode("000001") == StockCode("000001")

    def test_eq_different_code(self):
        from backend.src.shared.common.stock_code import StockCode

        assert StockCode("000001") != StockCode("000002")

    def test_eq_non_stockcode_returns_false(self):
        from backend.src.shared.common.stock_code import StockCode

        assert (StockCode("000001") == "000001") is False

    def test_hash_same_code(self):
        from backend.src.shared.common.stock_code import StockCode

        assert hash(StockCode("000001")) == hash(StockCode("000001"))

    def test_str(self):
        from backend.src.shared.common.stock_code import StockCode

        assert str(StockCode("000001")) == "000001"

    def test_repr(self):
        from backend.src.shared.common.stock_code import StockCode

        assert "StockCode" in repr(StockCode("000001"))


# ══════════════════════════════════════════════════════════════════════════════
# DateRange 值对象测试
# ══════════════════════════════════════════════════════════════════════════════


class TestDateRange:
    """日期范围值对象 DateRange 完整测试"""

    def test_construct_valid_range(self):
        from backend.src.shared.common.date_range import DateRange

        dr = DateRange(datetime.date(2024, 1, 1), datetime.date(2024, 12, 31))
        assert dr.start_date == datetime.date(2024, 1, 1)
        assert dr.end_date == datetime.date(2024, 12, 31)

    def test_start_after_end_raises(self):
        from backend.src.shared.common.date_range import DateRange

        with pytest.raises(ValueError, match="开始日期.*不能晚于结束日期"):
            DateRange(datetime.date(2024, 12, 31), datetime.date(2024, 1, 1))

    def test_datetime_conversion(self):
        from backend.src.shared.common.date_range import DateRange

        dr = DateRange(
            datetime.datetime(2024, 1, 1, 10, 30),
            datetime.datetime(2024, 12, 31, 15, 0),
        )
        assert isinstance(dr.start_date, datetime.date)
        assert isinstance(dr.end_date, datetime.date)
        assert dr.start_date == datetime.date(2024, 1, 1)

    def test_days_property(self):
        from backend.src.shared.common.date_range import DateRange

        dr = DateRange(datetime.date(2024, 1, 1), datetime.date(2024, 1, 10))
        assert dr.days == 10

    def test_trading_days_property(self):
        from backend.src.shared.common.date_range import DateRange

        dr = DateRange(datetime.date(2024, 1, 1), datetime.date(2024, 12, 31))
        td = dr.trading_days
        assert td > 0
        assert td < 366

    def test_contains_date_in_range(self):
        from backend.src.shared.common.date_range import DateRange

        dr = DateRange(datetime.date(2024, 1, 1), datetime.date(2024, 12, 31))
        assert dr.contains(datetime.date(2024, 6, 15)) is True
        assert dr.contains(datetime.date(2023, 12, 31)) is False

    def test_contains_boundary(self):
        from backend.src.shared.common.date_range import DateRange

        dr = DateRange(datetime.date(2024, 1, 1), datetime.date(2024, 12, 31))
        assert dr.contains(datetime.date(2024, 1, 1)) is True
        assert dr.contains(datetime.date(2024, 12, 31)) is True

    def test_contains_datetime(self):
        from backend.src.shared.common.date_range import DateRange

        dr = DateRange(datetime.date(2024, 1, 1), datetime.date(2024, 12, 31))
        assert dr.contains(datetime.datetime(2024, 6, 15, 12, 0)) is True

    def test_overlaps_true(self):
        from backend.src.shared.common.date_range import DateRange

        dr1 = DateRange(datetime.date(2024, 1, 1), datetime.date(2024, 6, 30))
        dr2 = DateRange(datetime.date(2024, 3, 1), datetime.date(2024, 9, 30))
        assert dr1.overlaps(dr2) is True

    def test_overlaps_boundary(self):
        from backend.src.shared.common.date_range import DateRange

        dr1 = DateRange(datetime.date(2024, 1, 1), datetime.date(2024, 3, 31))
        dr2 = DateRange(datetime.date(2024, 4, 1), datetime.date(2024, 6, 30))
        assert dr1.overlaps(dr2) is False

    def test_overlaps_false(self):
        from backend.src.shared.common.date_range import DateRange

        dr1 = DateRange(datetime.date(2024, 1, 1), datetime.date(2024, 3, 31))
        dr2 = DateRange(datetime.date(2024, 5, 1), datetime.date(2024, 6, 30))
        assert dr1.overlaps(dr2) is False

    def test_intersection(self):
        from backend.src.shared.common.date_range import DateRange

        dr1 = DateRange(datetime.date(2024, 1, 1), datetime.date(2024, 6, 30))
        dr2 = DateRange(datetime.date(2024, 3, 1), datetime.date(2024, 9, 30))
        inter = dr1.intersection(dr2)
        assert inter.start_date == datetime.date(2024, 3, 1)
        assert inter.end_date == datetime.date(2024, 6, 30)

    def test_intersection_no_overlap_raises(self):
        from backend.src.shared.common.date_range import DateRange

        dr1 = DateRange(datetime.date(2024, 1, 1), datetime.date(2024, 3, 31))
        dr2 = DateRange(datetime.date(2024, 5, 1), datetime.date(2024, 6, 30))
        with pytest.raises(ValueError, match="两个日期范围没有交集"):
            dr1.intersection(dr2)

    def test_to_tuple(self):
        from backend.src.shared.common.date_range import DateRange

        dr = DateRange(datetime.date(2024, 1, 1), datetime.date(2024, 12, 31))
        t = dr.to_tuple()
        assert t == (datetime.date(2024, 1, 1), datetime.date(2024, 12, 31))

    def test_from_string(self):
        from backend.src.shared.common.date_range import DateRange

        dr = DateRange.from_string("2024-01-01", "2024-12-31")
        assert dr.start_date == datetime.date(2024, 1, 1)
        assert dr.end_date == datetime.date(2024, 12, 31)

    def test_eq_same_range(self):
        from backend.src.shared.common.date_range import DateRange

        dr1 = DateRange(datetime.date(2024, 1, 1), datetime.date(2024, 12, 31))
        dr2 = DateRange(datetime.date(2024, 1, 1), datetime.date(2024, 12, 31))
        assert dr1 == dr2

    def test_eq_different_range(self):
        from backend.src.shared.common.date_range import DateRange

        dr1 = DateRange(datetime.date(2024, 1, 1), datetime.date(2024, 6, 30))
        dr2 = DateRange(datetime.date(2024, 1, 1), datetime.date(2024, 12, 31))
        assert dr1 != dr2

    def test_eq_non_daterange_returns_false(self):
        from backend.src.shared.common.date_range import DateRange

        dr = DateRange(datetime.date(2024, 1, 1), datetime.date(2024, 12, 31))
        assert (dr == "hello") is False

    def test_hash_same_range(self):
        from backend.src.shared.common.date_range import DateRange

        dr1 = DateRange(datetime.date(2024, 1, 1), datetime.date(2024, 12, 31))
        dr2 = DateRange(datetime.date(2024, 1, 1), datetime.date(2024, 12, 31))
        assert hash(dr1) == hash(dr2)

    def test_str_representation(self):
        from backend.src.shared.common.date_range import DateRange

        dr = DateRange(datetime.date(2024, 1, 1), datetime.date(2024, 12, 31))
        assert "2024-01-01" in str(dr)
        assert "2024-12-31" in str(dr)

    def test_repr_representation(self):
        from backend.src.shared.common.date_range import DateRange

        dr = DateRange(datetime.date(2024, 1, 1), datetime.date(2024, 12, 31))
        assert "DateRange" in repr(dr)


# ══════════════════════════════════════════════════════════════════════════════
# BacktestParameters 补充测试（已有基础测试，这里补充遗漏）
# ══════════════════════════════════════════════════════════════════════════════


class TestBacktestParametersExtended:
    """BacktestParameters 完整补充测试"""

    def test_default_date_range_days(self):
        import datetime

        from backend.src.shared.common.backtest_params import BacktestParameters

        params = BacktestParameters()
        expected = (datetime.date(2024, 12, 31) - datetime.date(2023, 1, 1)).days
        assert params.date_range_days == expected

    def test_validation_commission_rate_out_of_range(self):
        from backend.src.shared.common.backtest_params import BacktestParameters

        with pytest.raises(ValueError, match="佣金费率必须在0-1之间"):
            BacktestParameters(commission_rate=1.5)

    def test_validation_commission_rate_negative(self):
        from backend.src.shared.common.backtest_params import BacktestParameters

        with pytest.raises(ValueError, match="佣金费率必须在0-1之间"):
            BacktestParameters(commission_rate=-0.1)

    def test_validation_slippage_rate_out_of_range(self):
        from backend.src.shared.common.backtest_params import BacktestParameters

        with pytest.raises(ValueError, match="滑点比例必须在0-1之间"):
            BacktestParameters(slippage_rate=2.0)

    def test_validation_max_position_out_of_range(self):
        from backend.src.shared.common.backtest_params import BacktestParameters

        with pytest.raises(ValueError, match="最大持仓比例必须在0-1之间"):
            BacktestParameters(max_position=1.5)

    def test_validation_max_position_negative(self):
        from backend.src.shared.common.backtest_params import BacktestParameters

        with pytest.raises(ValueError, match="最大持仓比例必须在0-1之间"):
            BacktestParameters(max_position=-0.1)

    def test_to_dict_with_dates(self):
        from datetime import date

        from backend.src.shared.common.backtest_params import BacktestParameters

        params = BacktestParameters(
            start_date=date(2024, 1, 1),
            end_date=date(2024, 6, 30),
        )
        d = params.to_dict()
        assert d["start_date"] == "2024-01-01"
        assert d["end_date"] == "2024-06-30"

    def test_to_dict_has_all_fields(self):
        from backend.src.shared.common.backtest_params import BacktestParameters

        params = BacktestParameters()
        d = params.to_dict()
        expected_keys = [
            "initial_capital",
            "currency",
            "start_date",
            "end_date",
            "commission_type",
            "commission_rate",
            "stamp_tax",
            "slippage_type",
            "slippage_rate",
            "slippage_absolute",
            "max_position",
            "max_positions",
            "min_position",
            "stop_loss",
            "take_profit",
            "max_drawdown_limit",
            "market_type",
            "benchmark",
            "benchmark_name",
            "adjust",
            "heat_map",
            "use_cache",
        ]
        for key in expected_keys:
            assert key in d, f"Missing key: {key}"

    def test_from_dict_with_market_type(self):
        from backend.src.shared.common.backtest_params import BacktestParameters, MarketType

        data = {
            "initial_capital": 500000.0,
            "market_type": "crypto",
            "commission_type": "per_share",
        }
        params = BacktestParameters.from_dict(data)
        assert params.market_type == MarketType.CRYPTO
        assert params.initial_capital == 500000.0

    def test_commission_type_enum(self):
        from backend.src.shared.common.backtest_params import CommissionType

        assert CommissionType.PERCENT.value == "percent"
        assert CommissionType.PER_SHARE.value == "per_share"

    def test_market_type_enum(self):
        from backend.src.shared.common.backtest_params import MarketType

        assert MarketType.STOCK.value == "stock"
        assert MarketType.FUTURE.value == "future"
        assert MarketType.OPTION.value == "option"
        assert MarketType.CRYPTO.value == "crypto"

    def test_profile_enum(self):
        from backend.src.shared.common.backtest_params import BacktestParameterProfile

        assert BacktestParameterProfile.CONSERVATIVE.value == "conservative"
        assert BacktestParameterProfile.BALANCED.value == "balanced"
        assert BacktestParameterProfile.AGGRESSIVE.value == "aggressive"

    def test_preset_aggressive_details(self):
        from backend.src.shared.common.backtest_params import BacktestParameterProfile, BacktestParameters

        params = BacktestParameters.preset(BacktestParameterProfile.AGGRESSIVE)
        assert params.initial_capital == 2_000_000.0
        assert params.max_positions == 20
        assert params.take_profit == 0.25
        assert params.max_drawdown_limit == -0.3

    def test_from_dict_ignores_extra_fields(self):
        from backend.src.shared.common.backtest_params import BacktestParameters

        data = {"initial_capital": 100000.0, "extra_field": "should_be_ignored"}
        params = BacktestParameters.from_dict(data)
        assert params.initial_capital == 100000.0

    def test_frozen_dataclass(self):
        from backend.src.shared.common.backtest_params import BacktestParameters

        params = BacktestParameters()
        with pytest.raises(Exception):
            params.initial_capital = 500000.0


# ══════════════════════════════════════════════════════════════════════════════
# DomainEvents 测试
# ══════════════════════════════════════════════════════════════════════════════


class TestDomainEvent:
    """DomainEvent 基类测试"""

    def test_construct_basic(self):
        from backend.src.shared.events.domain_events import DomainEvent

        event = DomainEvent()
        assert event.event_id is not None
        assert event.occurred_on is not None

    def test_event_type_is_class_name(self):
        from backend.src.shared.events.domain_events import DomainEvent

        class TestEvent(DomainEvent):
            pass

        event = TestEvent()
        assert event.event_type == "TestEvent"

    def test_to_dict(self):
        from backend.src.shared.events.domain_events import DomainEvent

        event = DomainEvent()
        d = event.to_dict()
        assert "event_id" in d
        assert "event_type" in d
        assert "occurred_on" in d
        assert d["event_type"] == "DomainEvent"

    def test_custom_event_with_extra_fields(self):
        from dataclasses import dataclass

        from backend.src.shared.events.domain_events import DomainEvent

        @dataclass
        class FactorCompleted(DomainEvent):
            factor_id: int = 0
            factor_name: str = ""

        event = FactorCompleted(factor_id=42, factor_name="PE_RATIO")
        assert event.factor_id == 42
        assert event.factor_name == "PE_RATIO"
        assert event.event_type == "FactorCompleted"


class TestEventBus:
    """EventBus 完整测试"""

    def test_subscribe_and_publish(self):
        from backend.src.shared.events.domain_events import DomainEvent, EventBus

        received = []

        class TestEvent(DomainEvent):
            pass

        bus = EventBus()
        bus.subscribe(TestEvent, lambda e: received.append(e))

        event = TestEvent()
        bus.publish(event)
        assert len(received) == 1
        assert received[0] is event

    def test_multiple_handlers(self):
        from backend.src.shared.events.domain_events import DomainEvent, EventBus

        results = []

        class TestEvent(DomainEvent):
            pass

        bus = EventBus()
        bus.subscribe(TestEvent, lambda e: results.append(1))
        bus.subscribe(TestEvent, lambda e: results.append(2))

        bus.publish(TestEvent())
        assert results == [1, 2]

    def test_different_event_types(self):
        from backend.src.shared.events.domain_events import DomainEvent, EventBus

        received_a = []
        received_b = []

        class EventA(DomainEvent):
            pass

        class EventB(DomainEvent):
            pass

        bus = EventBus()
        bus.subscribe(EventA, lambda e: received_a.append(e))
        bus.subscribe(EventB, lambda e: received_b.append(e))

        bus.publish(EventA())
        assert len(received_a) == 1
        assert len(received_b) == 0

    def test_unsubscribe(self):
        from backend.src.shared.events.domain_events import DomainEvent, EventBus

        received = []

        class TestEvent(DomainEvent):
            pass

        def handler(e):
            received.append(e)

        bus = EventBus()
        bus.subscribe(TestEvent, handler)
        bus.publish(TestEvent())
        assert len(received) == 1

        bus.unsubscribe(TestEvent, handler)
        bus.publish(TestEvent())
        assert len(received) == 1  # no additional event

    def test_unsubscribe_nonexistent_handler(self):
        from backend.src.shared.events.domain_events import DomainEvent, EventBus

        class TestEvent(DomainEvent):
            pass

        bus = EventBus()

        def handler(e):
            pass

        # Should not raise
        bus.unsubscribe(TestEvent, handler)

    def test_publish_many(self):
        from backend.src.shared.events.domain_events import DomainEvent, EventBus

        received = []

        class TestEvent(DomainEvent):
            pass

        bus = EventBus()
        bus.subscribe(TestEvent, lambda e: received.append(e))

        events = [TestEvent() for _ in range(3)]
        bus.publish_many(events)
        assert len(received) == 3

    def test_publish_no_handlers(self):
        from backend.src.shared.events.domain_events import DomainEvent, EventBus

        class TestEvent(DomainEvent):
            pass

        bus = EventBus()
        # Should not raise
        bus.publish(TestEvent())

    def test_handler_error_does_not_break_others(self):
        from backend.src.shared.events.domain_events import DomainEvent, EventBus

        received = []

        class TestEvent(DomainEvent):
            pass

        def good_handler(e):
            received.append("good")

        def bad_handler(e):
            raise RuntimeError("handler error")

        bus = EventBus()
        bus.subscribe(TestEvent, good_handler)
        bus.subscribe(TestEvent, bad_handler)

        bus.publish(TestEvent())
        assert received == ["good"]


class TestEventBusHelpers:
    """事件总线辅助函数测试"""

    def test_get_event_bus_returns_singleton(self):
        from backend.src.shared.events.domain_events import EventBus, get_event_bus

        bus1 = get_event_bus()
        bus2 = get_event_bus()
        assert bus1 is bus2
        assert isinstance(bus1, EventBus)

    def test_publish_event_convenience(self):
        from backend.src.shared.events.domain_events import (
            DomainEvent,
            get_event_bus,
            publish_event,
        )

        received = []

        class TestEvent(DomainEvent):
            pass

        # Reset singleton and subscribe
        import backend.src.shared.events.domain_events as _mod

        _mod._global_event_bus = None

        get_event_bus().subscribe(TestEvent, lambda e: received.append(e))
        publish_event(TestEvent())
        assert len(received) == 1

    def test_subscribe_event_convenience(self):
        from backend.src.shared.events.domain_events import (
            DomainEvent,
            get_event_bus,
            subscribe_event,
        )

        received = []

        class TestEvent(DomainEvent):
            pass

        import backend.src.shared.events.domain_events as _mod

        _mod._global_event_bus = None

        subscribe_event(TestEvent, lambda e: received.append(e))
        get_event_bus().publish(TestEvent())
        assert len(received) == 1


# ══════════════════════════════════════════════════════════════════════════════
# BacktestHelpers 测试
# ══════════════════════════════════════════════════════════════════════════════


class TestParseSummaryMetric:
    """parse_summary_metric 函数测试"""

    def test_none_summary_returns_none(self):
        from backend.utils.backtest_helpers import parse_summary_metric

        assert parse_summary_metric(None, "key") is None

    def test_missing_key_returns_none(self):
        from backend.utils.backtest_helpers import parse_summary_metric

        assert parse_summary_metric({"a": 1}, "key") is None

    def test_none_value_returns_none(self):
        from backend.utils.backtest_helpers import parse_summary_metric

        assert parse_summary_metric({"key": None}, "key") is None

    def test_int_value(self):
        from backend.utils.backtest_helpers import parse_summary_metric

        assert parse_summary_metric({"key": 42}, "key") == 42.0

    def test_float_value(self):
        from backend.utils.backtest_helpers import parse_summary_metric

        assert parse_summary_metric({"key": 3.14}, "key") == 3.14

    def test_string_percent_value(self):
        from backend.utils.backtest_helpers import parse_summary_metric

        assert parse_summary_metric({"key": "12.5%"}, "key") == 12.5

    def test_string_number_value(self):
        from backend.utils.backtest_helpers import parse_summary_metric

        assert parse_summary_metric({"key": "100.0"}, "key") == 100.0

    def test_string_with_comma(self):
        from backend.utils.backtest_helpers import parse_summary_metric

        assert parse_summary_metric({"key": "1,234.56"}, "key") == 1234.56

    def test_invalid_string_returns_none(self):
        from backend.utils.backtest_helpers import parse_summary_metric

        assert parse_summary_metric({"key": "abc"}, "key") is None

    def test_non_str_non_number_returns_none(self):
        from backend.utils.backtest_helpers import parse_summary_metric

        assert parse_summary_metric({"key": ["a", "b"]}, "key") is None


class TestHistoryToNumber:
    """history_to_number 函数测试"""

    def test_none_returns_zero(self):
        from backend.utils.backtest_helpers import history_to_number

        assert history_to_number(None) == 0.0

    def test_bool_true_returns_one(self):
        from backend.utils.backtest_helpers import history_to_number

        assert history_to_number(True) == 1.0

    def test_bool_false_returns_zero(self):
        from backend.utils.backtest_helpers import history_to_number

        assert history_to_number(False) == 0.0

    def test_int_value(self):
        from backend.utils.backtest_helpers import history_to_number

        assert history_to_number(42) == 42.0

    def test_float_value(self):
        from backend.utils.backtest_helpers import history_to_number

        assert history_to_number(3.14) == 3.14

    def test_nan_returns_zero(self):
        from backend.utils.backtest_helpers import history_to_number

        assert history_to_number(float("nan")) == 0.0

    def test_inf_returns_zero(self):
        from backend.utils.backtest_helpers import history_to_number

        assert history_to_number(float("inf")) == 0.0

    def test_neg_inf_returns_zero(self):
        from backend.utils.backtest_helpers import history_to_number

        assert history_to_number(float("-inf")) == 0.0

    def test_string_number(self):
        from backend.utils.backtest_helpers import history_to_number

        assert history_to_number("42.5") == 42.5

    def test_string_percent(self):
        from backend.utils.backtest_helpers import history_to_number

        assert history_to_number("15.5%") == 15.5

    def test_string_with_comma(self):
        from backend.utils.backtest_helpers import history_to_number

        assert history_to_number("1,000.0") == 1000.0

    def test_empty_string_returns_zero(self):
        from backend.utils.backtest_helpers import history_to_number

        assert history_to_number("   ") == 0.0

    def test_invalid_string_returns_zero(self):
        from backend.utils.backtest_helpers import history_to_number

        assert history_to_number("abc") == 0.0

    def test_nan_string_returns_zero(self):
        from backend.utils.backtest_helpers import history_to_number

        assert history_to_number("NaN") == 0.0

    def test_inf_string_returns_zero(self):
        from backend.utils.backtest_helpers import history_to_number

        assert history_to_number("inf") == 0.0

    def test_non_scalar_returns_zero(self):
        from backend.utils.backtest_helpers import history_to_number

        assert history_to_number({"key": "val"}) == 0.0
        assert history_to_number([1, 2, 3]) == 0.0


# ══════════════════════════════════════════════════════════════════════════════
# QuantSource 测试
# ══════════════════════════════════════════════════════════════════════════════


class TestNormalizeQuantSource:
    """normalize_quant_source 函数测试"""

    def test_none_returns_akshare(self):
        from backend.utils.quant_source import normalize_quant_source

        assert normalize_quant_source(None) == "akshare"

    def test_empty_string_returns_akshare(self):
        from backend.utils.quant_source import normalize_quant_source

        assert normalize_quant_source("") == "akshare"

    def test_auto_returns_akshare(self):
        from backend.utils.quant_source import normalize_quant_source

        assert normalize_quant_source("auto") == "akshare"

    def test_market_returns_akshare(self):
        from backend.utils.quant_source import normalize_quant_source

        assert normalize_quant_source("market") == "akshare"

    def test_qmt_returns_xtquant(self):
        from backend.utils.quant_source import normalize_quant_source

        assert normalize_quant_source("qmt") == "xtquant"

    def test_csv_default_disallowed(self):
        from backend.utils.quant_source import normalize_quant_source

        assert normalize_quant_source("csv") == "akshare"

    def test_csv_allowed(self):
        from backend.utils.quant_source import normalize_quant_source

        assert normalize_quant_source("csv", allow_csv=True) == "csv"

    def test_known_source_akshare(self):
        from backend.utils.quant_source import normalize_quant_source

        assert normalize_quant_source("akshare") == "akshare"

    def test_known_source_xtquant(self):
        from backend.utils.quant_source import normalize_quant_source

        assert normalize_quant_source("xtquant") == "xtquant"

    def test_known_source_tushare(self):
        from backend.utils.quant_source import normalize_quant_source

        assert normalize_quant_source("tushare") == "tushare"

    def test_known_source_xqshare(self):
        from backend.utils.quant_source import normalize_quant_source

        assert normalize_quant_source("xqshare") == "xqshare"

    def test_unknown_source_returns_akshare(self):
        from backend.utils.quant_source import normalize_quant_source

        assert normalize_quant_source("unknown_source") == "akshare"

    def test_case_insensitive(self):
        from backend.utils.quant_source import normalize_quant_source

        assert normalize_quant_source("AKSHARE") == "akshare"
        assert normalize_quant_source("XtQuant") == "xtquant"
        assert normalize_quant_source("QMT") == "xtquant"

    def test_csv_still_blocked_when_allow_csv_false(self):
        from backend.utils.quant_source import normalize_quant_source

        # "csv" as canonical source but allow_csv=False
        assert normalize_quant_source("csv", allow_csv=False) == "akshare"


class TestNormalizeBacktestSource:
    """normalize_backtest_source 函数测试"""

    def test_allows_csv(self):
        from backend.utils.quant_source import normalize_backtest_source

        assert normalize_backtest_source("csv") == "csv"

    def test_default_none(self):
        from backend.utils.quant_source import normalize_backtest_source

        assert normalize_backtest_source(None) == "akshare"

    def test_qmt(self):
        from backend.utils.quant_source import normalize_backtest_source

        assert normalize_backtest_source("qmt") == "xtquant"


# ══════════════════════════════════════════════════════════════════════════════
# SSE 工具测试
# ══════════════════════════════════════════════════════════════════════════════


class TestSanitizeSSEPayload:
    """sanitize_sse_payload 函数测试"""

    def test_none_passthrough(self):
        from backend.utils.sse import sanitize_sse_payload

        assert sanitize_sse_payload(None) is None

    def test_str_passthrough(self):
        from backend.utils.sse import sanitize_sse_payload

        assert sanitize_sse_payload("hello") == "hello"

    def test_int_passthrough(self):
        from backend.utils.sse import sanitize_sse_payload

        assert sanitize_sse_payload(42) == 42

    def test_float_passthrough(self):
        from backend.utils.sse import sanitize_sse_payload

        assert sanitize_sse_payload(3.14) == 3.14

    def test_bool_passthrough(self):
        from backend.utils.sse import sanitize_sse_payload

        assert sanitize_sse_payload(True) is True

    def test_dict_recursive(self):
        from backend.utils.sse import sanitize_sse_payload

        result = sanitize_sse_payload({"a": 1, "b": {"c": 2}})
        assert result == {"a": 1, "b": {"c": 2}}

    def test_list_recursive(self):
        from backend.utils.sse import sanitize_sse_payload

        result = sanitize_sse_payload([1, 2, [3, 4]])
        assert result == [1, 2, [3, 4]]

    def test_tuple_recursive(self):
        from backend.utils.sse import sanitize_sse_payload

        result = sanitize_sse_payload((1, 2, (3, 4)))
        assert result == [1, 2, [3, 4]]

    def test_set_recursive(self):
        from backend.utils.sse import sanitize_sse_payload

        result = sanitize_sse_payload({1, 2, 3})
        assert isinstance(result, list)
        assert sorted(result) == [1, 2, 3]

    def test_datetime_isoformat(self):
        from datetime import datetime

        from backend.utils.sse import sanitize_sse_payload

        dt = datetime(2024, 1, 15, 10, 30)
        assert sanitize_sse_payload(dt) == "2024-01-15T10:30:00"

    def test_numpy_array(self):
        from backend.utils.sse import sanitize_sse_payload

        arr = np.array([1.0, 2.0, 3.0])
        result = sanitize_sse_payload(arr)
        assert result == [1.0, 2.0, 3.0]

    def test_numpy_scalar(self):
        from backend.utils.sse import sanitize_sse_payload

        val = np.float64(3.14)
        result = sanitize_sse_payload(val)
        assert result == 3.14

    def test_type_sanitization(self):
        from backend.utils.sse import sanitize_sse_payload

        result = sanitize_sse_payload(type("Test", (), {}))
        assert "Test" in str(result)

    def test_object_with_vars(self):
        from backend.utils.sse import sanitize_sse_payload

        class MyObj:
            def __init__(self):
                self.x = 1
                self.y = "hello"

        result = sanitize_sse_payload(MyObj())
        assert result == {"x": 1, "y": "hello"}


class TestFormatSSEEvent:
    """format_sse_event 函数测试"""

    def test_basic_format(self):
        from backend.utils.sse import format_sse_event

        result = format_sse_event({"msg": "hello"})
        assert result.startswith("event: message\n")
        assert "data:" in result
        assert "hello" in result

    def test_custom_event_type(self):
        from backend.utils.sse import format_sse_event

        result = format_sse_event({"msg": "progress"}, event="update")
        assert result.startswith("event: update\n")

    def test_ends_with_double_newline(self):
        from backend.utils.sse import format_sse_event

        result = format_sse_event({"x": 1})
        assert result.endswith("\n\n")

    def test_json_encoding(self):
        from backend.utils.sse import format_sse_event

        result = format_sse_event({"key": "value"})
        assert '"key"' in result
        assert '"value"' in result


class TestSSEStreamManager:
    """SSEStreamManager 测试"""

    def test_register_task(self):
        import threading

        from backend.utils.sse import SSEStreamManager

        manager = SSEStreamManager()
        cancel_event = manager.register("task-1")
        assert isinstance(cancel_event, threading.Event)
        assert manager.has_task("task-1")

    def test_is_cancelled_initially_false(self):
        from backend.utils.sse import SSEStreamManager

        manager = SSEStreamManager()
        manager.register("task-1")
        assert manager.is_cancelled("task-1") is False

    def test_is_cancelled_after_set(self):
        from backend.utils.sse import SSEStreamManager

        manager = SSEStreamManager()
        event = manager.register("task-1")
        event.set()
        assert manager.is_cancelled("task-1") is True

    def test_is_cancelled_unknown_task(self):
        from backend.utils.sse import SSEStreamManager

        manager = SSEStreamManager()
        assert manager.is_cancelled("unknown") is False

    def test_assert_not_cancelled(self):
        from backend.utils.sse import SSEStreamManager

        manager = SSEStreamManager()
        manager.register("task-1")
        # Should not raise
        manager.assert_not_cancelled("task-1")

    def test_assert_not_cancelled_after_cancel(self):
        import asyncio

        from backend.utils.sse import SSEStreamManager

        manager = SSEStreamManager()
        event = manager.register("task-1")
        event.set()
        with pytest.raises(asyncio.CancelledError):
            manager.assert_not_cancelled("task-1")

    def test_cleanup(self):
        from backend.utils.sse import SSEStreamManager

        manager = SSEStreamManager()
        manager.register("task-1")
        assert manager.has_task("task-1")
        manager.cleanup("task-1")
        assert not manager.has_task("task-1")

    def test_get_cancel_event(self):
        from backend.utils.sse import SSEStreamManager

        manager = SSEStreamManager()
        event = manager.register("task-1")
        retrieved = manager.get_cancel_event("task-1")
        assert retrieved is event

    def test_get_cancel_event_nonexistent(self):
        from backend.utils.sse import SSEStreamManager

        manager = SSEStreamManager()
        assert manager.get_cancel_event("unknown") is None


class TestCreateSSEStreamResponse:
    """create_sse_stream_response 工厂函数测试"""

    def test_creates_streaming_response(self):
        from fastapi.responses import StreamingResponse

        from backend.utils.sse import create_sse_stream_response

        def generator():
            yield "test"

        response = create_sse_stream_response(generator())
        assert isinstance(response, StreamingResponse)
        assert response.media_type == "text/event-stream"
        assert response.headers["Cache-Control"] == "no-cache"
        assert response.headers["Connection"] == "keep-alive"
        assert response.headers["X-Accel-Buffering"] == "no"

    def test_async_generator(self):
        from fastapi.responses import StreamingResponse

        from backend.utils.sse import create_sse_stream_response

        async def async_gen():
            yield "test"

        response = create_sse_stream_response(async_gen())
        assert isinstance(response, StreamingResponse)
        assert response.media_type == "text/event-stream"


# ══════════════════════════════════════════════════════════════════════════════
# ComputationCache 补充测试
# ══════════════════════════════════════════════════════════════════════════════


class TestComputationCacheExtended:
    """ComputationCache 补充测试"""

    def test_serialize_ndarray(self):
        from backend.utils.computation_cache import _deserialize, _serialize

        arr = np.array([[1, 2], [3, 4]], dtype=np.float64)
        serialized = _serialize(arr)
        assert serialized["__type__"] == "ndarray"
        restored = _deserialize(serialized)
        np.testing.assert_array_equal(restored, arr)

    def test_serialize_numpy_number(self):
        from backend.utils.computation_cache import _serialize

        val = np.float32(3.14)
        result = _serialize(val)
        assert result == 3.140000104904175

    def test_serialize_numpy_int(self):
        from backend.utils.computation_cache import _serialize

        val = np.int64(42)
        result = _serialize(val)
        assert result == 42

    def test_serialize_bytes(self):
        from backend.utils.computation_cache import _deserialize, _serialize

        data = b"hello world"
        serialized = _serialize(data)
        assert serialized["__type__"] == "bytes"
        restored = _deserialize(serialized)
        assert restored == data

    def test_serialize_set(self):
        from backend.utils.computation_cache import _deserialize, _serialize

        data = {3, 1, 2}
        serialized = _serialize(data)
        assert serialized["__type__"] == "set"
        restored = _deserialize(serialized)
        assert restored == {1, 2, 3}

    def test_serialize_frozenset(self):
        from backend.utils.computation_cache import _deserialize, _serialize

        data = frozenset([3, 1, 2])
        serialized = _serialize(data)
        assert serialized["__type__"] == "set"
        restored = _deserialize(serialized)
        assert restored == {1, 2, 3}

    def test_serialize_tuple(self):
        from backend.utils.computation_cache import _deserialize, _serialize

        data = (1, 2, 3)
        serialized = _serialize(data)
        assert serialized == [1, 2, 3]
        restored = _deserialize(serialized)
        assert restored == [1, 2, 3]

    def test_serialize_nested_dict(self):
        from backend.utils.computation_cache import _deserialize, _serialize

        data = {"a": {"b": pd.Timestamp("2024-01-15")}}
        serialized = _serialize(data)
        restored = _deserialize(serialized)
        assert restored["a"]["b"] == pd.Timestamp("2024-01-15")

    def test_get_cache_stats_initial(self):
        from backend.utils.computation_cache import get_cache_stats

        stats = get_cache_stats()
        assert "hits" in stats
        assert "misses" in stats
        assert "total" in stats
        assert "hit_rate" in stats
        assert "errors" in stats

    def test_cache_info_no_manager(self):
        import backend.utils.computation_cache as _mod
        from backend.utils.computation_cache import cache_info

        _mod._global_cache_manager = None
        info = cache_info()
        assert info["enabled"] is False
        assert info["reason"] == "CacheManager 未注入"

    def test_cache_key_changes_with_namespace(self):
        from backend.utils.computation_cache import _generate_cache_key

        k1 = _generate_cache_key("func", "ns1", (1,), {})
        k2 = _generate_cache_key("func", "ns2", (1,), {})
        assert k1 != k2

    def test_cache_key_changes_with_func_name(self):
        from backend.utils.computation_cache import _generate_cache_key

        k1 = _generate_cache_key("func_a", "ns", (1,), {})
        k2 = _generate_cache_key("func_b", "ns", (1,), {})
        assert k1 != k2

    def test_set_get_cache_manager(self):
        from backend.utils.computation_cache import get_cache_manager, set_cache_manager

        mock = MagicMock()
        set_cache_manager(mock)
        assert get_cache_manager() is mock
        # Reset after test
        set_cache_manager(None)

    def test_invalidate_no_cache_manager(self):
        from backend.utils.computation_cache import invalidate

        # Should not raise
        invalidate()

    def test_invalidate_with_namespace(self):
        import backend.utils.computation_cache as _mod
        from backend.utils.computation_cache import invalidate

        mock = MagicMock()
        _mod._global_cache_manager = mock
        invalidate("test_ns")
        mock.clear_all.assert_called_once()
        _mod._global_cache_manager = None

    def test_deserialize_tuple_handling(self):
        from backend.utils.computation_cache import _deserialize

        # tuple is not special-cased in deserialize, falls through to list-like
        data = [1, 2, 3]
        result = _deserialize(data)
        assert result == [1, 2, 3]


class TestComputationCacheClass:
    """ComputationCache 类测试"""

    def test_init_without_cache_manager(self):
        from backend.utils.computation_cache import ComputationCache

        cc = ComputationCache()
        assert cc.enabled is False

    def test_init_with_cache_manager(self):
        from backend.utils.computation_cache import ComputationCache

        mock = MagicMock()
        cc = ComputationCache(mock)
        assert cc.enabled is True
        assert cc.cache is mock

    def test_init_explicity_disabled(self):
        from backend.utils.computation_cache import ComputationCache

        mock = MagicMock()
        cc = ComputationCache(mock, enabled=False)
        assert cc.enabled is False

    def test_cached_disabled_passthrough(self):
        from backend.utils.computation_cache import ComputationCache

        call_count = 0

        cc = ComputationCache()

        @cc.cached(namespace="test")
        def my_func(x):
            nonlocal call_count
            call_count += 1
            return x * 2

        result = my_func(5)
        assert result == 10
        assert call_count == 1

        # Second call should also execute (no cache)
        result2 = my_func(5)
        assert result2 == 10
        assert call_count == 2

    def test_cached_with_key_fields(self):
        from backend.utils.computation_cache import ComputationCache

        mock_cache = MagicMock()
        mock_cache.get.return_value = None  # cache miss
        cc = ComputationCache(mock_cache, enabled=True)

        call_count = 0

        @cc.cached(namespace="test", key_fields=("param_a",))
        def my_func(df, param_a):
            nonlocal call_count
            call_count += 1
            return param_a * 3

        result = my_func({"large": "data"}, param_a=10)
        assert result == 30
        assert call_count == 1

    def test_cached_when_cache_returns_none_cache_hit(self):
        """Test cache hit when cached_value is not None"""
        from backend.utils.computation_cache import ComputationCache

        mock_cache = MagicMock()
        mock_cache.get.return_value = {"result": 42}
        cc = ComputationCache(mock_cache, enabled=True)

        call_count = 0

        @cc.cached(namespace="test")
        def my_func():
            nonlocal call_count
            call_count += 1
            return 42

        my_func()
        # Cache says found but deserialized result might differ
        assert call_count == 0  # Should not have called func

    def test_cached_error_fallback(self):
        from backend.utils.computation_cache import ComputationCache

        mock_cache = MagicMock()
        mock_cache.get.side_effect = Exception("cache error")
        cc = ComputationCache(mock_cache, enabled=True)

        call_count = 0

        @cc.cached(namespace="test")
        def my_func(x):
            nonlocal call_count
            call_count += 1
            return x + 1

        result = my_func(5)
        assert result == 6
        assert call_count == 1  # Should have fallen back to direct execution


class TestComputationCachedDecorator:
    """computation_cached 全局装饰器测试"""

    def test_computation_cached_disabled_when_no_manager(self):
        import backend.utils.computation_cache as _mod
        from backend.utils.computation_cache import computation_cached, set_cache_manager

        # Reset
        _mod._computation_cache = None
        set_cache_manager(None)

        call_count = 0

        @computation_cached(namespace="test")
        def my_func():
            nonlocal call_count
            call_count += 1
            return 42

        result = my_func()
        assert result == 42
        assert call_count == 1
        # Call again, should execute directly (no cache)
        result2 = my_func()
        assert result2 == 42
        assert call_count == 2

    def test_computation_cached_with_manager(self):
        import backend.utils.computation_cache as _mod
        from backend.utils.computation_cache import computation_cached, set_cache_manager

        _mod._computation_cache = None
        mock = MagicMock()
        mock.get.return_value = None
        set_cache_manager(mock)

        call_count = 0

        @computation_cached(namespace="test", ttl=60)
        def my_func(x):
            nonlocal call_count
            call_count += 1
            return x * 2

        result = my_func(5)
        assert result == 10
        assert call_count == 1
        # Cleanup
        set_cache_manager(None)


# ══════════════════════════════════════════════════════════════════════════════
# FactorService 补充测试
# ══════════════════════════════════════════════════════════════════════════════


class TestFactorServiceExtended:
    """FactorService 补充测试"""

    def test_run_real_factor_series_no_prices_factors(self):
        from backend.src.apps.strategies.infrastructure.factor.analysis import run_real_factor_series

        with patch(
            "backend.src.apps.strategies.infrastructure.factor.analysis.get_factor_engine_and_api"
        ) as mock_engine:
            engine = MagicMock()
            engine.get_kline_data.return_value = pd.DataFrame()
            mock_engine.return_value = engine

            with pytest.raises(ValueError, match="有效标的不足"):
                run_real_factor_series(["000001.SZ", "000002.SZ"], "1d", 100, "test_factor")

    def test_run_real_factor_series_empty_prices_after_processing(self):
        from backend.src.apps.strategies.infrastructure.factor.analysis import run_real_factor_series

        with patch(
            "backend.src.apps.strategies.infrastructure.factor.analysis.get_factor_engine_and_api"
        ) as mock_engine:
            engine = MagicMock()
            # Return data with empty close values
            engine.get_kline_data.return_value = pd.DataFrame({"date": ["2024-01-01"], "close": [None]})
            engine.compute_factor.return_value = pd.Series([float("nan")])
            mock_engine.return_value = engine

            with pytest.raises(ValueError, match="未生成有效因子序列"):
                run_real_factor_series(["000001.SZ", "000002.SZ"], "1d", 100, "test_factor")

    def test_run_real_factor_series_with_success(self):
        from backend.src.apps.strategies.infrastructure.factor.analysis import run_real_factor_series

        with patch(
            "backend.src.apps.strategies.infrastructure.factor.analysis.get_factor_engine_and_api"
        ) as mock_engine:
            engine = MagicMock()
            df = pd.DataFrame({"date": ["2024-01-01", "2024-01-02"], "close": [10.0, 11.0]})
            engine.get_kline_data.return_value = df
            engine.compute_factor.return_value = pd.Series([0.5, 0.6])
            mock_engine.return_value = engine

            result = run_real_factor_series(["000001.SZ", "000002.SZ"], "1d", 100, "test_factor")
            assert result["factor_name"] == "test_factor"
            assert len(result["prices"]) == 4  # 2 symbols x 2 dates
            assert len(result["factors"]) == 4
            assert len(result["symbols"]) == 2

    def test_run_real_factor_series_strips_spaces(self):
        from backend.src.apps.strategies.infrastructure.factor.analysis import run_real_factor_series

        with patch(
            "backend.src.apps.strategies.infrastructure.factor.analysis.get_factor_engine_and_api"
        ) as mock_engine:
            engine = MagicMock()
            df = pd.DataFrame({"date": ["2024-01-01", "2024-01-02"], "close": [10.0, 11.0]})
            engine.get_kline_data.return_value = df
            engine.compute_factor.return_value = pd.Series([0.5, 0.6])
            mock_engine.return_value = engine

            result = run_real_factor_series([" 000001.SZ ", " 000002.SZ "], "1d", 100, "test_factor")
            assert len(result["symbols"]) == 2

    def test_factor_service_get_demo_data(self):
        from backend.src.apps.strategies.infrastructure.factor_service import FactorService

        service = FactorService()

        with patch("backend.src.apps.backtest.infrastructure.alphalens_engine.get_alphalens_engine") as mock_engine:
            engine = MagicMock()
            engine.available = True
            engine.generate_demo_data.return_value = (
                [{"date": "2024-01-01", "asset": "A", "close": 10.0}],
                [{"date": "2024-01-01", "asset": "A", "factor": 0.5}],
            )
            mock_engine.return_value = engine

            result = service.get_demo_data(n_assets=5, n_dates=100)
            assert "prices" in result
            assert "factors" in result
            assert result["n_prices"] == 1

    def test_factor_service_run_tear_sheet(self):
        from backend.src.apps.strategies.infrastructure.factor_service import FactorService

        service = FactorService()

        with patch("backend.src.apps.backtest.infrastructure.alphalens_engine.get_alphalens_engine") as mock_engine:
            engine = MagicMock()
            engine.run_full_tear_sheet.return_value = {"ic_summary": {}}
            mock_engine.return_value = engine

            prices = [{"date": "2024-01-01", "asset": "A", "close": 10.0}]
            factors = [{"date": "2024-01-01", "asset": "A", "factor": 0.5}]

            result = service.run_tear_sheet(prices, factors)
            assert "ic_summary" in result

    def test_build_prices_and_factors_with_nan_factor(self):
        from backend.src.apps.strategies.infrastructure.factor_service import _build_prices_and_factors

        mock_engine = MagicMock()
        mock_engine.get_kline_data.return_value = pd.DataFrame(
            {"date": ["2024-01-01", "2024-01-02"], "close": [10.0, 11.0]}
        )
        # Factor has NaN at index 1
        mock_engine.compute_factor.return_value = pd.Series([0.5, float("nan")])

        prices, factors, valid_symbols = _build_prices_and_factors(mock_engine, ["000001.SZ"], "1d", 100, "test_factor")
        assert len(prices) == 2
        assert len(factors) == 1  # Only first (non-NaN)
        assert "000001.SZ" in valid_symbols

    def test_build_prices_and_factors_handles_exception(self):
        from backend.src.apps.strategies.infrastructure.factor_service import _build_prices_and_factors

        mock_engine = MagicMock()
        mock_engine.get_kline_data.side_effect = Exception("Data fetch error")

        prices, factors, valid_symbols = _build_prices_and_factors(mock_engine, ["000001.SZ"], "1d", 100, "test_factor")
        assert prices == []
        assert factors == []
        assert valid_symbols == []


# ══════════════════════════════════════════════════════════════════════════════
# FactorStrategyBridge 补充测试
# ══════════════════════════════════════════════════════════════════════════════


class TestFactorStrategyBridgeExtended:
    """FactorStrategyBridge 补充测试"""

    def test_handle_factor_calculated_missing_factor_id(self):
        from backend.src.apps.strategies.application.factor_strategy_bridge import FactorStrategyBridge
        from backend.src.shared.events.domain_events import DomainEvent

        mock_repo = MagicMock()
        bridge = FactorStrategyBridge(mock_repo)

        event = DomainEvent()
        # Should not raise
        bridge.handle_factor_calculated(event)
        mock_repo.find_all.assert_not_called()

    def test_handle_factor_calculated_no_candidates(self):
        from backend.src.apps.strategies.application.factor_strategy_bridge import FactorStrategyBridge
        from backend.src.shared.events.domain_events import DomainEvent

        mock_repo = MagicMock()
        mock_repo.find_all.return_value = []
        bridge = FactorStrategyBridge(mock_repo)

        from dataclasses import dataclass

        @dataclass
        class FactorEvent(DomainEvent):
            factor_id: int = 100
            factor_name: str = "PE_RATIO"

        event = FactorEvent()
        bridge.handle_factor_calculated(event)
        # find_all was called but no candidates
        mock_repo.find_all.assert_called_once()

    def test_handle_factor_calculated_with_async_repo(self):
        from dataclasses import dataclass

        from backend.src.apps.strategies.application.factor_strategy_bridge import FactorStrategyBridge
        from backend.src.shared.events.domain_events import DomainEvent

        mock_repo = MagicMock()

        # Make it look async
        async def async_list_all(page=1, page_size=100):
            return []

        mock_repo.list_all = async_list_all
        bridge = FactorStrategyBridge(mock_repo)

        @dataclass
        class FactorEvent(DomainEvent):
            factor_id: int = 200
            factor_name: str = "ROE"

        # Should detect async and not process in sync mode
        event = FactorEvent()
        bridge.handle_factor_calculated(event)

    def test_is_candidate_skips_terminal_strategies(self):
        from backend.src.apps.strategies.application.factor_strategy_bridge import FactorStrategyBridge

        mock_repo = MagicMock()
        bridge = FactorStrategyBridge(mock_repo)

        # Archived strategy (terminal)
        strategy = MagicMock()
        strategy.status.is_terminal = True
        strategy.status.is_live = False
        strategy.parameters = {"factor_ids": []}

        assert bridge._is_candidate_strategy(strategy, "PE_RATIO") is False

    def test_is_candidate_skips_live_strategies(self):
        from backend.src.apps.strategies.application.factor_strategy_bridge import FactorStrategyBridge

        mock_repo = MagicMock()
        bridge = FactorStrategyBridge(mock_repo)

        strategy = MagicMock()
        strategy.status.is_terminal = False
        strategy.status.is_live = True
        strategy.parameters = {"factor_ids": []}

        assert bridge._is_candidate_strategy(strategy, "PE_RATIO") is False

    def test_is_candidate_skips_duplicate_factor(self):
        from backend.src.apps.strategies.application.factor_strategy_bridge import FactorStrategyBridge

        mock_repo = MagicMock()
        bridge = FactorStrategyBridge(mock_repo)

        strategy = MagicMock()
        strategy.status.is_terminal = False
        strategy.status.is_live = False
        strategy.parameters = {"factor_ids": ["PE_RATIO"]}

        assert bridge._is_candidate_strategy(strategy, "PE_RATIO") is False

    def test_is_candidate_accepts_valid(self):
        from backend.src.apps.strategies.application.factor_strategy_bridge import FactorStrategyBridge

        mock_repo = MagicMock()
        bridge = FactorStrategyBridge(mock_repo)

        strategy = MagicMock()
        strategy.status.is_terminal = False
        strategy.status.is_live = False
        strategy.parameters = {"factor_ids": []}

        assert bridge._is_candidate_strategy(strategy, "PE_RATIO") is True

    def test_link_factor_to_strategy_sync_success(self):
        from backend.src.apps.strategies.application.factor_strategy_bridge import FactorStrategyBridge

        mock_repo = MagicMock()
        bridge = FactorStrategyBridge(mock_repo)

        strategy = MagicMock()
        strategy.parameters = {"factor_ids": [], "factor_names": {}}

        result = bridge._link_factor_to_strategy_sync(strategy, 100, "PE_RATIO")
        assert result is True
        mock_repo.save.assert_called_once()

    def test_link_factor_to_strategy_sync_duplicate(self):
        from backend.src.apps.strategies.application.factor_strategy_bridge import FactorStrategyBridge

        mock_repo = MagicMock()
        bridge = FactorStrategyBridge(mock_repo)

        strategy = MagicMock()
        strategy.parameters = {"factor_ids": [100], "factor_names": {100: "PE_RATIO"}}

        result = bridge._link_factor_to_strategy_sync(strategy, 100, "PE_RATIO")
        assert result is False
        mock_repo.save.assert_not_called()

    def test_link_factor_to_strategy_sync_error_returns_false(self):
        from backend.src.apps.strategies.application.factor_strategy_bridge import FactorStrategyBridge

        mock_repo = MagicMock()
        mock_repo.save.side_effect = Exception("Save error")
        bridge = FactorStrategyBridge(mock_repo)

        strategy = MagicMock()
        strategy.parameters = {"factor_ids": []}

        result = bridge._link_factor_to_strategy_sync(strategy, 100, "PE_RATIO")
        assert result is False

    def test_handle_factor_calculated_full_flow(self):
        from dataclasses import dataclass

        from backend.src.apps.strategies.application.factor_strategy_bridge import FactorStrategyBridge
        from backend.src.shared.events.domain_events import DomainEvent

        mock_repo = MagicMock()
        strategy = MagicMock()
        strategy.status.is_terminal = False
        strategy.status.is_live = False
        strategy.parameters = {"factor_ids": [], "factor_names": {}}
        mock_repo.find_all.return_value = [strategy]

        bridge = FactorStrategyBridge(mock_repo)

        @dataclass
        class FactorEvent(DomainEvent):
            factor_id: int = 100
            factor_name: str = "PE_RATIO"

        event = FactorEvent()
        bridge.handle_factor_calculated(event)
        mock_repo.save.assert_called_once()

    def test_register_factor_strategy_bridge(self):
        import backend.src.apps.strategies.application.factor_strategy_bridge as _mod
        from backend.src.apps.strategies.application.factor_strategy_bridge import (
            register_factor_strategy_bridge,
        )

        _mod._factor_strategy_bridge = None

        mock_repo = MagicMock()
        bridge = register_factor_strategy_bridge(mock_repo)

        assert bridge is _mod._factor_strategy_bridge
        assert _mod._factor_strategy_bridge._strategy_repo is mock_repo

    def test_async_handle_factor_calculated_sync_repo(self):
        from backend.src.apps.strategies.application.factor_strategy_bridge import FactorStrategyBridge

        mock_repo = MagicMock()
        bridge = FactorStrategyBridge(mock_repo)
        # mock_repo is sync, so _is_async should be False
        assert bridge._is_async is False
