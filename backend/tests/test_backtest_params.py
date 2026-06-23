"""共享回测参数测试"""

from datetime import date

import pytest

from backend.src.shared.common.backtest_params import (
    BacktestParameterProfile,
    BacktestParameters,
    CommissionType,
)


class TestBacktestParameters:
    """测试共享回测参数"""

    def test_default_creation(self):
        """测试默认参数创建"""
        params = BacktestParameters()
        assert params.initial_capital == 1_000_000.0
        assert params.currency == "CNY"
        assert params.commission_rate == 0.0003
        assert params.max_position == 0.2

    def test_custom_creation(self):
        """测试自定义参数创建"""
        params = BacktestParameters(
            initial_capital=2_000_000.0,
            start_date=date(2024, 1, 1),
            end_date=date(2024, 6, 30),
            commission_rate=0.0005,
            max_position=0.3,
        )
        assert params.initial_capital == 2_000_000.0
        assert params.start_date == date(2024, 1, 1)
        assert params.end_date == date(2024, 6, 30)
        assert params.commission_rate == 0.0005
        assert params.max_position == 0.3

    def test_validation_invalid_capital(self):
        """测试资金验证"""
        with pytest.raises(ValueError, match="初始资金必须大于0"):
            BacktestParameters(initial_capital=0)

    def test_validation_invalid_dates(self):
        """测试日期验证"""
        with pytest.raises(ValueError, match="开始日期不能晚于结束日期"):
            BacktestParameters(
                start_date=date(2024, 6, 30),
                end_date=date(2024, 1, 1),
            )

    def test_to_dict(self):
        """测试转换为字典"""
        params = BacktestParameters(
            initial_capital=1_000_000.0,
            commission_rate=0.0003,
        )
        d = params.to_dict()
        assert d["initial_capital"] == 1_000_000.0
        assert d["commission_rate"] == 0.0003
        assert d["currency"] == "CNY"

    def test_from_dict(self):
        """测试从字典创建"""
        data = {
            "initial_capital": 500_000.0,
            "start_date": "2024-01-01",
            "end_date": "2024-12-31",
            "commission_type": "percent",
            "commission_rate": 0.0002,
        }
        params = BacktestParameters.from_dict(data)
        assert params.initial_capital == 500_000.0
        assert params.start_date == date(2024, 1, 1)
        assert params.end_date == date(2024, 12, 31)
        assert params.commission_type == CommissionType.PERCENT

    def test_preset_conservative(self):
        """测试保守型预设"""
        params = BacktestParameters.preset(BacktestParameterProfile.CONSERVATIVE)
        assert params.initial_capital == 500_000.0
        assert params.max_position == 0.1
        assert params.stop_loss == -0.03

    def test_preset_balanced(self):
        """测试平衡型预设"""
        params = BacktestParameters.preset(BacktestParameterProfile.BALANCED)
        assert params.initial_capital == 1_000_000.0
        assert params.max_position == 0.2
        assert params.stop_loss == -0.05

    def test_preset_aggressive(self):
        """测试激进型预设"""
        params = BacktestParameters.preset(BacktestParameterProfile.AGGRESSIVE)
        assert params.initial_capital == 2_000_000.0
        assert params.max_position == 0.3
        assert params.stop_loss == -0.08

    def test_date_range_days(self):
        """测试回测天数计算"""
        params = BacktestParameters(
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
        )
        assert params.date_range_days == 365
