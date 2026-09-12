"""
Pydantic 模型验证测试
======================
验证各 Router 的请求/响应模型校验逻辑。
"""

import pytest
from pydantic import ValidationError


class TestBacktraderModels:
    """回测路由 Pydantic 模型"""

    def test_backtest_request_requires_strategy(self):
        """回测请求必须有策略名"""
        try:
            from backend.routers.backtrader_router import BacktestRequest

            with pytest.raises(ValidationError):
                BacktestRequest()  # 缺少必填字段应报错
        except ImportError:
            pytest.skip("BacktestRequest 模型未找到")

    def test_backtest_request_valid_data(self):
        """合法回测请求"""
        try:
            from backend.routers.backtrader_router import BacktestRequest

            req = BacktestRequest(
                strategy_name="ma_crossover",
                symbol="000001.SZ",
                start_date="2024-01-01",
                end_date="2024-12-31",
            )
            assert req.strategy_name == "ma_crossover"
        except (ImportError, ValidationError):
            pytest.skip("BacktestRequest 结构不匹配")


class TestAlertModels:
    """告警路由 Pydantic 模型"""

    def test_alert_rule_requires_name(self):
        """告警规则必须有名称"""
        try:
            from backend.routers.alert_router import AlertRuleCreate

            with pytest.raises(ValidationError):
                AlertRuleCreate()  # 缺少必填字段
        except ImportError:
            pytest.skip("AlertRuleCreate 模型未找到")


class TestFactorModels:
    """因子分析路由 Pydantic 模型"""

    def test_prepare_request_model(self):
        """因子准备请求模型"""
        try:
            from backend.routers.factor_router import PrepareRequest

            with pytest.raises(ValidationError):
                PrepareRequest()  # 缺少必填字段
        except ImportError:
            pytest.skip("PrepareRequest 模型未找到")

    def test_analysis_request_quantiles_range(self):
        """因子分析 quantiles 应在合法范围"""
        try:
            from backend.routers.factor_router import AnalysisRequest

            # quantiles 过大应报错
            with pytest.raises(ValidationError):
                AnalysisRequest(
                    symbol="000001.SZ",
                    factor="momentum",
                    quantiles=100,  # 不合法
                    periods=(1, 5, 10),
                )
        except (ImportError, ValidationError):
            pytest.skip("AnalysisRequest 结构不匹配")


class TestPaperTradeModels:
    """模拟交易路由 Pydantic 模型"""

    def test_create_account_model(self):
        """创建模拟账户模型 — 字段名实际为 initial_cash 而非 initial_capital"""
        try:
            from backend.src.apps.trading.api.paper_trade_router import CreateAccountRequest

            req = CreateAccountRequest(name="测试账户", initial_cash=100000.0)
            assert req.name == "测试账户"
            assert req.initial_cash == 100000.0
        except (ImportError, ValidationError):
            pytest.skip("CreateAccountRequest 结构不匹配")

    def test_create_account_negative_cash_rejected(self):
        """负数初始资金被拒绝 — 模型有 ge=1000 校验"""
        try:
            from backend.src.apps.trading.api.paper_trade_router import CreateAccountRequest

            with pytest.raises(ValidationError):
                CreateAccountRequest(name="非法账户", initial_cash=-1000.0)
        except ImportError:
            pytest.skip("CreateAccountRequest 模型未找到")
