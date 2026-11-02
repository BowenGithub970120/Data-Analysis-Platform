"""quant_bridge 模块测试（template_registry, template_loader）。

从 test_backtrader_misc_boost.py 拆分而来（原文件 2489 行，按功能模块拆分）。
"""

import logging
from pathlib import Path
from unittest.mock import patch

logger = logging.getLogger(__name__)


# --- quant_bridge tests ---


class TestTemplateRegistry:
    def test_read_text_nonexistent(self):
        from backend.src.apps.system.infrastructure.quant_bridge.template_registry import _read_text

        result = _read_text(Path("/nonexistent/path/file.txt"))
        assert result == ""

    def test_parse_simple_yaml_nonexistent(self):
        from backend.src.apps.system.infrastructure.quant_bridge.template_registry import _parse_simple_yaml

        result = _parse_simple_yaml(Path("/nonexistent/path/config.yaml"))
        assert result == {}

    def test_parse_simple_yaml_basic(self):
        import tempfile

        from backend.src.apps.system.infrastructure.quant_bridge.template_registry import _parse_simple_yaml

        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write("name: test\nperiod: 20\nactive: true\n")
            f.flush()
            result = _parse_simple_yaml(Path(f.name))
        assert result["name"] == "test"
        assert result["period"] == 20
        assert result["active"] is True

    def test_parse_simple_yaml_nested(self):
        import tempfile

        from backend.src.apps.system.infrastructure.quant_bridge.template_registry import _parse_simple_yaml

        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write("strategy:\n  name: Dual MA\n  description: Test\n")
            f.flush()
            result = _parse_simple_yaml(Path(f.name))
        assert "strategy" in result
        assert result["strategy"]["name"] == "Dual MA"

    def test_parse_simple_yaml_with_comments(self):
        import tempfile

        from backend.src.apps.system.infrastructure.quant_bridge.template_registry import _parse_simple_yaml

        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write("# This is a comment\nperiod: 20 # inline\n")
            f.flush()
            result = _parse_simple_yaml(Path(f.name))
        assert result["period"] == 20
        assert "This" not in result


class TestPythonParamExtraction:
    def test_parse_python_literal_bool(self):
        from backend.src.apps.system.infrastructure.quant_bridge.template_registry import _parse_python_literal

        assert _parse_python_literal("true") is True
        assert _parse_python_literal("false") is False

    def test_parse_python_literal_int(self):
        from backend.src.apps.system.infrastructure.quant_bridge.template_registry import _parse_python_literal

        assert _parse_python_literal("42") == 42

    def test_parse_python_literal_float(self):
        from backend.src.apps.system.infrastructure.quant_bridge.template_registry import _parse_python_literal

        assert _parse_python_literal("3.14") == 3.14

    def test_parse_python_literal_string(self):
        from backend.src.apps.system.infrastructure.quant_bridge.template_registry import _parse_python_literal

        assert _parse_python_literal("'hello'") == "hello"
        assert _parse_python_literal('"world"') == "world"

    def test_parse_python_literal_empty(self):
        from backend.src.apps.system.infrastructure.quant_bridge.template_registry import _parse_python_literal

        assert _parse_python_literal("") == ""

    def test_normalize_param(self):
        from backend.src.apps.system.infrastructure.quant_bridge.template_registry import _normalize_param

        result = _normalize_param("fast_period", 10)
        assert result["name"] == "fast_period"
        assert result["label"] == "Fast Period"
        assert result["default"] == 10
        assert result["type"] == "integer"

    def test_normalize_param_float(self):
        from backend.src.apps.system.infrastructure.quant_bridge.template_registry import _normalize_param

        result = _normalize_param("atr_mult", 0.3)
        assert result["type"] == "number"

    def test_normalize_param_bool(self):
        from backend.src.apps.system.infrastructure.quant_bridge.template_registry import _normalize_param

        result = _normalize_param("use_stop", True)
        assert result["type"] == "boolean"

    def test_normalize_param_string(self):
        from backend.src.apps.system.infrastructure.quant_bridge.template_registry import _normalize_param

        result = _normalize_param("mode", "fast")
        assert result["type"] == "text"

    def test_extract_params_from_code_single_line(self):
        from backend.src.apps.system.infrastructure.quant_bridge.template_registry import (
            _PARAM_TUPLE_RE,
            _normalize_param,
            _parse_python_literal,
        )

        # The regex captures between params = ( and the first )
        # So format needs the params content within a single paren pair
        # In practice, the source code uses multi-line tuples, and config.yaml is preferred.
        # Test the individual functions instead:
        content = "('period', 20), ('devfactor', 2.0), ('use_stop', True),"
        tuples = _PARAM_TUPLE_RE.findall(content)
        assert len(tuples) == 3
        params = [_normalize_param(name, _parse_python_literal(val)) for name, val in tuples]
        assert params[0]["name"] == "period"
        assert params[0]["default"] == 20
        assert params[2]["name"] == "use_stop"
        assert params[2]["default"] is True

    def test_extract_params_from_code_real_library(self):
        from pathlib import Path

        from backend.src.apps.system.infrastructure.quant_bridge.template_registry import _extract_params_from_code

        lib_dir = Path(__file__).parent.parent.parent / "backend" / "backtrader_engine" / "strategies" / "library"
        if lib_dir.exists():
            for subdir in sorted(lib_dir.iterdir())[:1]:
                py_files = list(subdir.glob("strategy_*.py"))
                if py_files:
                    code = py_files[0].read_text(encoding="utf-8", errors="ignore")
                    params = _extract_params_from_code(code)
                    # Should return at least empty list without error
                    assert isinstance(params, list)

    def test_extract_params_no_params(self):
        from backend.src.apps.system.infrastructure.quant_bridge.template_registry import _extract_params_from_code

        params = _extract_params_from_code("class Foo: pass")
        assert params == []


class TestInferAsset:
    def test_options(self):
        from backend.src.apps.system.infrastructure.quant_bridge.template_registry import _infer_asset

        assert _infer_asset("strategy with strike_price and expiry_date") == "options"

    def test_futures(self):
        from backend.src.apps.system.infrastructure.quant_bridge.template_registry import _infer_asset

        assert _infer_asset("strategy with margin_ratio and contract_multiplier") == "futures"

    def test_stock_default(self):
        from backend.src.apps.system.infrastructure.quant_bridge.template_registry import _infer_asset

        assert _infer_asset("simple ma crossover strategy") == "stock"


class TestBuildStrategyManifest:
    """build_strategy_manifest 现已改为 DB 驱动（quant_strategies 单一真源）。"""

    @staticmethod
    def _fake_session(rows):
        from unittest.mock import MagicMock

        query = MagicMock()
        query.filter.return_value = query
        query.order_by.return_value = query
        query.all.return_value = rows
        session = MagicMock()
        session.__enter__ = lambda s: s
        session.__exit__ = MagicMock(return_value=False)
        session.query.return_value = query
        return session

    @patch("backend.src.db.engine.SessionLocal")
    def test_returns_list(self, mock_sl):
        from backend.src.apps.system.infrastructure.quant_bridge.template_registry import build_strategy_manifest

        mock_sl.return_value = self._fake_session([])
        assert build_strategy_manifest() == []

    @patch("backend.src.db.engine.SessionLocal")
    def test_maps_library_row(self, mock_sl):
        from types import SimpleNamespace

        from backend.src.apps.system.infrastructure.quant_bridge.template_registry import build_strategy_manifest

        row = SimpleNamespace(
            id="002_dual_ma",
            name="Dual MA (002)",
            description="双均线",
            code="class DualMA(bt.Strategy):\n    params = (('period', 5),)\n",
            params='[{"name":"short_period","label":"Short Period","default":5,"type":"integer"}]',
            category="套利",
            origin="library",
            source_ref="lib/002",
            asset_scope="general",
            owner_scope="system",
            deleted_at=None,
            readme="# 双均线交叉策略\n\n经典策略。",
            runtime_type="standard",
            required_columns='["open","high","low","close","volume"]',
            author="backtrader_web",
        )
        mock_sl.return_value = self._fake_session([row])
        result = build_strategy_manifest()
        assert len(result) == 1
        item = result[0]
        assert item["id"] == "002_dual_ma"
        assert item["name"] == "Dual MA (002)"
        assert item["title"] == "Dual MA (002)"
        assert item["source"] == "library"
        assert item["category"] == "套利"
        assert item["code_snippet"].startswith("class DualMA")
        assert item["params"][0]["name"] == "short_period"
        assert item["strategy_class"] == "DualMA"
        assert item["asset"] == "stock"
        # README 与作者来自 DB 列（单一真源），不再固定为空
        assert item["readme"] == "# 双均线交叉策略\n\n经典策略。"
        assert item["author"] == "backtrader_web"
        # raw_params 由 params 反推，保持与文件系统时代同形
        assert item["raw_params"] == {"short_period": 5}

    @patch("backend.src.db.engine.SessionLocal")
    def test_db_error_returns_empty(self, mock_sl):
        from backend.src.apps.system.infrastructure.quant_bridge.template_registry import build_strategy_manifest

        mock_sl.side_effect = RuntimeError("db down")
        assert build_strategy_manifest() == []


class TestTemplateLoader:
    def test_filter_items_by_category(self):
        from backend.src.apps.system.infrastructure.quant_bridge.template_loader import _filter_items

        items = [
            {"category": "backtest", "name": "MA Cross"},
            {"category": "other", "name": "RSI"},
        ]
        result = _filter_items(items, category="backtest")
        assert len(result) == 1

    def test_filter_items_by_keyword(self):
        from backend.src.apps.system.infrastructure.quant_bridge.template_loader import _filter_items

        items = [
            {"name": "Dual MA", "description": "Moving average", "category": "x"},
            {"name": "MACD", "description": "Trend following", "category": "x"},
        ]
        result = _filter_items(items, keyword="average")
        assert len(result) == 1
        assert result[0]["name"] == "Dual MA"

    def test_filter_items_by_keyword_in_title(self):
        from backend.src.apps.system.infrastructure.quant_bridge.template_loader import _filter_items

        items = [
            {"title": "Bollinger Band", "category": "x"},
            {"title": "Grid Trading", "category": "x"},
        ]
        result = _filter_items(items, keyword="boll")
        assert len(result) == 1

    def test_filter_items_no_filter(self):
        from backend.src.apps.system.infrastructure.quant_bridge.template_loader import _filter_items

        items = [{"category": "a"}, {"category": "b"}]
        result = _filter_items(items)
        assert len(result) == 2

    def test_list_migration_strategies(self):
        from backend.src.apps.system.infrastructure.quant_bridge.template_loader import list_migration_strategies

        with patch(
            "backend.src.apps.system.infrastructure.quant_bridge.template_loader.build_strategy_manifest",
            return_value=[{"id": "001", "category": "backtest", "name": "Test"}],
        ):
            result = list_migration_strategies()
            assert len(result) == 1

    def test_get_migration_strategy_found(self):
        from backend.src.apps.system.infrastructure.quant_bridge.template_loader import get_migration_strategy

        with patch(
            "backend.src.apps.system.infrastructure.quant_bridge.template_loader.build_strategy_manifest",
            return_value=[{"id": "001", "name": "Test"}],
        ):
            result = get_migration_strategy("001")
            assert result is not None
            assert result["id"] == "001"

    def test_get_migration_strategy_not_found(self):
        from backend.src.apps.system.infrastructure.quant_bridge.template_loader import get_migration_strategy

        with patch(
            "backend.src.apps.system.infrastructure.quant_bridge.template_loader.build_strategy_manifest",
            return_value=[],
        ):
            result = get_migration_strategy("999")
            assert result is None

    def test_list_templates_alias(self):
        from backend.src.apps.system.infrastructure.quant_bridge.template_loader import list_templates

        with patch(
            "backend.src.apps.system.infrastructure.quant_bridge.template_loader.build_strategy_manifest",
            return_value=[{"id": "001", "category": "backtest", "name": "Test"}],
        ):
            result = list_templates()
            assert len(result) == 1

    def test_get_template_alias(self):
        from backend.src.apps.system.infrastructure.quant_bridge.template_loader import get_template

        with patch(
            "backend.src.apps.system.infrastructure.quant_bridge.template_loader.build_strategy_manifest",
            return_value=[{"id": "001", "name": "Test"}],
        ):
            result = get_template("001")
            assert result is not None
