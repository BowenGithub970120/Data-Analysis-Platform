"""
跨层集成测试 — 验证前后端 Schema 一致性
覆盖：
  - 后端 EditingRulesResponse Schema 与前端 editingRules 类型是否一致
  - 后端 TestFormulaResult.validation_errors 与前端 ValidationDetail 类型是否匹配
  - API 端点路径（/editing-rules, /test-formula）前后端是否对齐
  - code_type 参数在 API 调用链路中是否一致传递
"""

from __future__ import annotations

# ── 后端 Schema 定义 ──────────────────────────────────────────────────────


class TestEditingRulesSchemaAlignment:
    """验证后端 EditingRulesResponse 与前端 TypeScript 类型一致性"""

    def test_formula_rules_keys_match_frontend(self):
        """后端 formula 规则键名应与前端 factor.ts 中 getEditingRules 返回类型一致"""
        from backend.src.shared.schemas.factor import FormulaRules

        frontend_formula_fields = {
            "allowed_operators",
            "allowed_columns",
            "allowed_constants",
            "forbidden_patterns",
            "type_rules",
        }
        backend_fields = set(FormulaRules.model_fields.keys())
        assert frontend_formula_fields == backend_fields, (
            f"前后端 formula 字段不一致: 前端={frontend_formula_fields}, 后端={backend_fields}"
        )

    def test_python_rules_keys_match_frontend(self):
        """后端 python 规则键名应与前端 TypeScript 类型一致"""
        from backend.src.shared.schemas.factor import PythonRules

        frontend_python_fields = {
            "allowed_imports",
            "forbidden_imports",
            "required_class_structure",
            "allowed_base_methods",
            "forbidden_builtins",
            "output_type_rule",
        }
        backend_fields = set(PythonRules.model_fields.keys())
        assert frontend_python_fields == backend_fields, (
            f"前后端 python 字段不一致: 前端={frontend_python_fields}, 后端={backend_fields}"
        )

    def test_operator_spec_keys_match_frontend(self):
        from backend.src.shared.schemas.factor import OperatorSpec

        frontend_op_fields = {
            "name",
            "syntax",
            "parameters",
            "return_type",
            "category",
            "level",
            "description",
            "example",
        }
        backend_fields = set(OperatorSpec.model_fields.keys())
        assert frontend_op_fields == backend_fields

    def test_param_spec_keys_match_frontend(self):
        from backend.src.shared.schemas.factor import ParamSpec

        frontend_param_fields = {"name", "type", "required", "default", "description"}
        backend_fields = set(ParamSpec.model_fields.keys())
        assert frontend_param_fields == backend_fields

    def test_column_spec_keys_match_frontend(self):
        from backend.src.shared.schemas.factor import ColumnSpec

        frontend_col_fields = {"name", "type", "description"}
        backend_fields = set(ColumnSpec.model_fields.keys())
        assert frontend_col_fields == backend_fields

    def test_constant_spec_keys_match_frontend(self):
        from backend.src.shared.schemas.factor import ConstantSpec

        frontend_const_fields = {"name", "type", "value"}
        backend_fields = set(ConstantSpec.model_fields.keys())
        assert frontend_const_fields == backend_fields

    def test_editing_rule_keys_match_frontend(self):
        from backend.src.shared.schemas.factor import EditingRule

        frontend_rule_fields = {"name", "severity", "message", "suggestion"}
        backend_fields = set(EditingRule.model_fields.keys())
        assert frontend_rule_fields == backend_fields

    def test_type_rule_keys_match_frontend(self):
        from backend.src.shared.schemas.factor import TypeRule

        frontend_type_rule_fields = {"rule", "message", "check_method"}
        backend_fields = set(TypeRule.model_fields.keys())
        assert frontend_type_rule_fields == backend_fields

    def test_class_spec_keys_match_frontend(self):
        from backend.src.shared.schemas.factor import ClassSpec

        frontend_class_fields = {"base_class", "required_methods", "compute_signature"}
        backend_fields = set(ClassSpec.model_fields.keys())
        assert frontend_class_fields == backend_fields


class TestValidationDetailSchemaAlignment:
    """验证后端 TestFormulaResult.validation_errors 与前端 ValidationDetail 一致"""

    def test_validation_detail_keys_match_frontend(self):
        from backend.src.shared.schemas.factor import ValidationDetail

        frontend_vd_fields = {
            "rule_id",
            "severity",
            "node_type",
            "node_repr",
            "line",
            "column",
            "message",
            "suggestion",
        }
        backend_fields = set(ValidationDetail.model_fields.keys())
        assert frontend_vd_fields == backend_fields

    def test_test_formula_result_has_validation_errors(self):
        from backend.src.shared.schemas.factor import TestFormulaResult

        assert "validation_errors" in TestFormulaResult.model_fields

    def test_test_formula_request_has_code_type(self):
        from backend.src.shared.schemas.factor import TestFormulaRequest

        assert "code_type" in TestFormulaRequest.model_fields


def _factor_routes() -> list[str]:
    """聚合后的 factor 路由完整路径。

    FastAPI 0.162 起 ``APIRouter.include_router`` 只在 ``router.routes`` 里登记
    ``_IncludedRouter`` 私有对象（无 ``path`` 属性），真正的 APIRoute 挂在子路由
    模块上。这里从 factor_router 模块级导入的 4 个子路由收集路径并拼上聚合前缀，
    避免依赖 FastAPI 私有实现。
    """
    from backend.src.apps.strategies.api import factor_router as fr

    paths: list[str] = []
    for sub in (fr.tools_router, fr.analysis_router, fr.editor_router, fr.advanced_router):
        for route in sub.routes:
            path = getattr(route, "path", None)
            if path:
                paths.append(f"{fr.router.prefix}{path}")
    return paths


class TestAPIEndpointAlignment:
    """验证 API 端点路径前后端对齐"""

    def test_editing_rules_endpoint_path(self):
        """后端应有 editing-rules 路由"""
        # 聚合后的完整路径格式为 /api/factor/editing-rules
        routes = _factor_routes()
        assert any("editing-rules" in r for r in routes)

    def test_test_formula_endpoint_path(self):
        """后端应有 test-formula 路由"""
        routes = _factor_routes()
        assert any("test-formula" in r for r in routes)

    def test_definitions_endpoint_path(self):
        """后端应有 definitions 路由"""
        routes = _factor_routes()
        assert any("definitions" in r for r in routes)

    def test_router_prefix(self):
        """路由前缀应为 /api/factor"""
        from backend.src.apps.strategies.api.factor_router import router

        assert router.prefix == "/api/factor"


class TestCodeTypePropagation:
    """验证 code_type 参数在 API 调用链路中一致传递"""

    def test_router_passes_code_type_to_service(self):
        """路由层应将 code_type 传递给 service"""
        import asyncio
        from unittest.mock import MagicMock

        from backend.src.apps.strategies.api.factor_router import test_formula
        from backend.src.shared.schemas.factor import TestFormulaRequest

        mock_service = MagicMock()
        mock_service.test_formula.return_value = {"valid": True}
        req = TestFormulaRequest(formula="CLOSE", code_type="Python")

        asyncio.run(test_formula(req=req, service=mock_service))

        mock_service.test_formula.assert_called_once()
        _, kwargs = mock_service.test_formula.call_args
        assert kwargs["code_type"] == "Python"

    def test_code_type_default_value_backend(self):
        """后端 TestFormulaRequest 默认 code_type 应为 '公式'"""
        from backend.src.shared.schemas.factor import TestFormulaRequest

        req = TestFormulaRequest(formula="test")
        assert req.code_type == "公式"

    def test_code_type_values_consistent(self):
        """前后端 code_type 可选值应一致：'公式' / 'Python'"""
        valid_values = {"公式", "Python"}
        from backend.src.shared.schemas.factor import TestFormulaRequest

        for v in valid_values:
            req = TestFormulaRequest(formula="test", code_type=v)
            assert req.code_type == v


class TestFrontendTypeConsistency:
    """验证前端 TypeScript 类型定义的一致性"""

    def test_factor_ts_has_getEditingRules(self):
        """factor.ts 应导出 getEditingRules 方法"""
        from pathlib import Path

        factor_ts = Path("src/api/quant/factor.ts")
        if factor_ts.exists():
            content = factor_ts.read_text(encoding="utf-8")
            assert "getEditingRules" in content
            assert "/editing-rules" in content

    def test_factor_ts_has_testFormula(self):
        """factor.ts 应导出 testFormula 方法且包含 code_type"""
        from pathlib import Path

        factor_ts = Path("src/api/quant/factor.ts")
        if factor_ts.exists():
            content = factor_ts.read_text(encoding="utf-8")
            assert "testFormula" in content
            assert "/test-formula" in content
            assert "code_type" in content

    def test_useFactorEditor_has_codeType(self):
        """useFactorEditor.ts 应定义 codeType ref"""
        from pathlib import Path

        editor_ts = Path("src/views/quant-analysis/factor/composables/useFactorEditor.ts")
        if editor_ts.exists():
            content = editor_ts.read_text(encoding="utf-8")
            assert "codeType" in content
            assert "'公式'" in content or '"公式"' in content
            assert "'Python'" in content or '"Python"' in content

    def test_frontend_validation_detail_fields(self):
        """前端 ValidationDetail 接口字段应与后端一致"""
        from pathlib import Path

        editor_ts = Path("src/views/quant-analysis/factor/composables/useFactorEditor.ts")
        if editor_ts.exists():
            content = editor_ts.read_text(encoding="utf-8")
            assert "rule_id" in content
            assert "severity" in content
            assert "message" in content
            assert "suggestion" in content
            assert "line" in content
            assert "column" in content
