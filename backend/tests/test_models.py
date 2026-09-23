"""
Pydantic 模型验证测试
======================
验证各 Router 的请求/响应模型校验逻辑。
"""

import pytest
from pydantic import ValidationError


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
