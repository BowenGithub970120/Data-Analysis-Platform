"""
测试 backend.src.apps.strategies.api.factor_router — 因子编辑器增强端点
覆盖：
  - GET /editing-rules 返回正确结构
  - POST /test-formula 支持 code_type 参数
  - Pydantic 模型验证
"""

from __future__ import annotations

import asyncio
from unittest.mock import MagicMock

import pytest

from backend.src.shared.schemas.factor import TestFormulaRequest

# ── 路由端点测试 ──────────────────────────────────────────────────────────


class TestEditingRulesEndpoint:
    """测试 GET /editing-rules 端点"""

    @pytest.fixture
    def mock_service(self):
        service = MagicMock()
        service.get_editing_rules.return_value = {
            "formula": {
                "allowed_operators": [
                    {
                        "name": "MA",
                        "syntax": "MA(s, n)",
                        "parameters": [],
                        "return_type": "Series",
                        "category": "core",
                        "level": 0,
                        "description": "移动平均",
                        "example": "",
                    }
                ],
                "allowed_columns": [{"name": "CLOSE", "type": "Series[float]", "description": "收盘价"}],
                "allowed_constants": [{"name": "nan", "type": "float", "value": "float('nan')"}],
                "forbidden_patterns": [
                    {"name": "no_import", "severity": "error", "message": "禁止 import", "suggestion": None}
                ],
                "type_rules": [
                    {"rule": "output_must_be_series", "message": "因子输出必须为数值序列", "check_method": "runtime"}
                ],
            },
            "python": {
                "allowed_imports": ["pandas", "numpy", "math", "statistics"],
                "forbidden_imports": [
                    {"name": "no_os", "severity": "error", "message": "禁止导入 os", "suggestion": "无需文件系统操作"}
                ],
                "required_class_structure": {
                    "base_class": "FactorBase",
                    "required_methods": ["compute"],
                    "compute_signature": "compute(self, df)",
                },
                "allowed_base_methods": ["compute"],
                "forbidden_builtins": [{"name": "no_exec", "severity": "error", "message": "禁止调用 exec()"}],
                "output_type_rule": {
                    "rule": "compute_must_return_series",
                    "message": "必须返回 pd.Series",
                    "check_method": "runtime",
                },
            },
        }
        return service

    def test_editing_rules_returns_data(self, mock_service):
        """端点应返回 data 结构"""
        from backend.src.apps.strategies.api.factor_router import get_editing_rules

        result = asyncio.run(get_editing_rules(service=mock_service))
        assert result["data"] is not None

    def test_editing_rules_returns_no_error(self, mock_service):
        from backend.src.apps.strategies.api.factor_router import get_editing_rules

        result = asyncio.run(get_editing_rules(service=mock_service))
        assert result["error"] is None

    def test_editing_rules_has_formula_key(self, mock_service):
        from backend.src.apps.strategies.api.factor_router import get_editing_rules

        result = asyncio.run(get_editing_rules(service=mock_service))
        assert "formula" in result["data"]

    def test_editing_rules_has_python_key(self, mock_service):
        from backend.src.apps.strategies.api.factor_router import get_editing_rules

        result = asyncio.run(get_editing_rules(service=mock_service))
        assert "python" in result["data"]

    def test_editing_rules_success_message(self, mock_service):
        from backend.src.apps.strategies.api.factor_router import get_editing_rules

        result = asyncio.run(get_editing_rules(service=mock_service))
        assert result["message"] == "编辑规则获取成功"


class TestTestFormulaEndpoint:
    """测试 POST /test-formula 端点"""

    def _make_mock_service(self):
        service = MagicMock()
        service.test_formula.return_value = {
            "valid": True,
            "ic_mean": 0.05,
            "icir": 1.2,
            "ic_win_rate": 0.55,
            "sample_size": 200,
            "factor_stats": {"mean": 0.01, "std": 0.02, "min": -0.1, "max": 0.2},
        }
        return service

    def test_formula_mode_passes_code_type(self):
        """公式模式应传递 code_type='公式'"""
        from backend.src.apps.strategies.api.factor_router import test_formula

        mock_service = self._make_mock_service()
        req = TestFormulaRequest(formula="CLOSE - OPEN", code_type="公式")
        asyncio.run(test_formula(req=req, service=mock_service))
        mock_service.test_formula.assert_called_once_with(
            formula="CLOSE - OPEN",
            asset_class="stock",
            code_type="公式",
        )

    def test_python_mode_passes_code_type(self):
        """Python 模式应传递 code_type='Python'"""
        from backend.src.apps.strategies.api.factor_router import test_formula

        mock_service = self._make_mock_service()
        req = TestFormulaRequest(formula="class X: pass", code_type="Python")
        asyncio.run(test_formula(req=req, service=mock_service))
        mock_service.test_formula.assert_called_once_with(
            formula="class X: pass",
            asset_class="stock",
            code_type="Python",
        )

    def test_default_code_type_is_formula(self):
        """默认 code_type 应为 '公式'"""
        from backend.src.apps.strategies.api.factor_router import test_formula

        mock_service = self._make_mock_service()
        req = TestFormulaRequest(formula="CLOSE - OPEN")
        asyncio.run(test_formula(req=req, service=mock_service))
        mock_service.test_formula.assert_called_once()
        _, kwargs = mock_service.test_formula.call_args
        assert kwargs["code_type"] == "公式"


class TestTestFormulaRequestModel:
    """测试 TestFormulaRequest 模型"""

    def test_default_code_type(self):
        req = TestFormulaRequest(formula="test")
        assert req.code_type == "公式"

    def test_custom_code_type(self):
        req = TestFormulaRequest(formula="test", code_type="Python")
        assert req.code_type == "Python"

    def test_default_asset_class(self):
        req = TestFormulaRequest(formula="test")
        assert req.asset_class == "stock"

    def test_formula_required(self):
        with pytest.raises(Exception):
            TestFormulaRequest()


class TestValidationDetailModel:
    """测试 ValidationDetail 模型"""

    def test_create_validation_detail(self):
        from backend.src.shared.schemas.factor import ValidationDetail

        detail = ValidationDetail(
            rule_id="test_rule",
            severity="error",
            node_type="Call",
            node_repr="exec()",
            line=1,
            column=0,
            message="禁止调用 exec()",
            suggestion="直接使用表达式",
        )
        assert detail.rule_id == "test_rule"
        assert detail.severity == "error"
        assert detail.suggestion == "直接使用表达式"

    def test_validation_detail_optional_fields(self):
        from backend.src.shared.schemas.factor import ValidationDetail

        detail = ValidationDetail(
            rule_id="test",
            severity="warning",
            message="test message",
        )
        assert detail.node_type == ""
        assert detail.node_repr == ""
        assert detail.suggestion is None


class TestEditingRulesResponseModel:
    """测试 EditingRulesResponse 模型"""

    def test_create_full_response(self):
        from backend.src.shared.schemas.factor import (
            ClassSpec,
            ColumnSpec,
            ConstantSpec,
            EditingRule,
            EditingRulesResponse,
            FormulaRules,
            OperatorSpec,
            ParamSpec,
            PythonRules,
            TypeRule,
        )

        formula = FormulaRules(
            allowed_operators=[
                OperatorSpec(
                    name="MA",
                    syntax="MA(s, n)",
                    parameters=[ParamSpec(name="s", type="Series"), ParamSpec(name="n", type="int")],
                    return_type="Series",
                    category="core",
                    level=0,
                    description="移动平均",
                )
            ],
            allowed_columns=[ColumnSpec(name="CLOSE", type="Series[float]", description="收盘价")],
            allowed_constants=[ConstantSpec(name="nan", type="float", value="float('nan')")],
            forbidden_patterns=[EditingRule(name="no_import", severity="error", message="禁止 import")],
            type_rules=[TypeRule(rule="output_series", message="输出必须为序列", check_method="runtime")],
        )
        python = PythonRules(
            allowed_imports=["pandas", "numpy", "math", "statistics"],
            forbidden_imports=[EditingRule(name="no_os", severity="error", message="禁止 os")],
            required_class_structure=ClassSpec(
                base_class="FactorBase",
                required_methods=["compute"],
                compute_signature="compute(self, df: pd.DataFrame) -> pd.Series",
            ),
            allowed_base_methods=["compute"],
            forbidden_builtins=[EditingRule(name="no_exec", severity="error", message="禁止 exec")],
            output_type_rule=TypeRule(rule="series_output", message="必须返回 Series", check_method="runtime"),
        )
        response = EditingRulesResponse(formula=formula, python=python)
        assert len(response.formula.allowed_operators) == 1
        assert response.python.allowed_imports == ["pandas", "numpy", "math", "statistics"]
