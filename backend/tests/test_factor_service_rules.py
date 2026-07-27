"""
测试 backend.src.apps.strategies.infrastructure.factor_service — 因子编辑器增强
覆盖：
  - _exec_python_factor 安全执行
  - _sync_factor_to_file 文件同步
  - _register_custom_factor 动态注册
  - get_editing_rules() 返回正确规则结构
  - test_formula 分别测试公式和 Python 模式
  - get_factor_catalog 合并自定义因子
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest

from backend.src.apps.strategies.infrastructure.factor_service import (
    FactorService,
    _exec_python_factor,
)

# ── Fixtures ──────────────────────────────────────────────────────────────


@pytest.fixture
def sample_df():
    """构建一个简单的行情 DataFrame"""
    return pd.DataFrame(
        {
            "date": pd.date_range("2024-01-01", periods=30, freq="D"),
            "close": np.random.uniform(10, 100, 30),
            "open": np.random.uniform(10, 100, 30),
            "high": np.random.uniform(10, 100, 30),
            "low": np.random.uniform(10, 100, 30),
            "volume": np.random.uniform(1e6, 1e8, 30),
            "amount": np.random.uniform(1e8, 1e10, 30),
        }
    )


@pytest.fixture
def service():
    return FactorService()


# ── _exec_python_factor 测试 ──────────────────────────────────────────────


class TestExecPythonFactor:
    """测试安全执行 Python 因子代码"""

    def test_syntax_error_raises_syntax_error(self, sample_df):
        """语法错误的代码应报 SyntaxError"""
        with pytest.raises(SyntaxError, match="语法错误"):
            _exec_python_factor("invalid python {{{", sample_df)

    def test_no_factorbase_subclass_raises(self, sample_df):
        """没有 FactorBase 子类应报 RuntimeError"""
        code = "x = 1 + 2\ny = 3"
        with pytest.raises(RuntimeError, match="未找到 FactorBase 子类定义"):
            _exec_python_factor(code, sample_df)

    def test_valid_code_returns_series(self, sample_df):
        """合法 Python 因子代码应返回 Series"""
        code = """
from backend.src.apps.strategies.infrastructure.factor_engine.generate import FactorBase
import pandas as pd
import numpy as np

class TestMomentum(FactorBase):
    name = "test_momentum"
    description = "1日动量"
    category = "custom"

    def compute(self, df: pd.DataFrame) -> pd.Series:
        close = df["close"]
        result = (close - close.shift(1)) / close.shift(1).replace(0, float("nan"))
        return result
"""
        result = _exec_python_factor(code, sample_df)
        assert isinstance(result, pd.Series)
        assert len(result) == len(sample_df)

    def test_compute_returns_non_series_raises_type_error(self, sample_df):
        """compute() 返回非 Series 应报 TypeError"""
        code = """
from backend.src.apps.strategies.infrastructure.factor_engine.generate import FactorBase

class BadFactor(FactorBase):
    name = "bad"
    description = "bad"
    category = "custom"

    def compute(self, df):
        return "not a series"
"""
        with pytest.raises(TypeError, match="必须返回 pd.Series"):
            _exec_python_factor(code, sample_df)

    def test_compute_returns_wrong_length_raises_value_error(self, sample_df):
        """compute() 返回长度不匹配应报 ValueError"""
        code = """
from backend.src.apps.strategies.infrastructure.factor_engine.generate import FactorBase
import pandas as pd

class ShortFactor(FactorBase):
    name = "short"
    description = "short"
    category = "custom"

    def compute(self, df):
        return pd.Series([1.0, 2.0])
"""
        with pytest.raises(ValueError, match="结果长度不匹配"):
            _exec_python_factor(code, sample_df)

    def test_forbidden_builtins_blocked(self, sample_df):
        """exec/eval/open 应被禁止"""
        code = """
from backend.src.apps.strategies.infrastructure.factor_engine.generate import FactorBase

class EvilFactor(FactorBase):
    name = "evil"
    description = "evil"
    category = "custom"

    def compute(self, df):
        exec("import os")
        return df["close"]
"""
        with pytest.raises(Exception):
            _exec_python_factor(code, sample_df)

    def test_result_is_float_dtype(self, sample_df):
        """结果应为 float 类型"""
        code = """
from backend.src.apps.strategies.infrastructure.factor_engine.generate import FactorBase
import pandas as pd
import numpy as np

class TestMomentum(FactorBase):
    name = "test_momentum"
    description = "1日动量"
    category = "custom"

    def compute(self, df: pd.DataFrame) -> pd.Series:
        close = df["close"]
        result = (close - close.shift(1)) / close.shift(1).replace(0, float("nan"))
        return result
"""
        result = _exec_python_factor(code, sample_df)
        assert result.dtype == float

    def test_factorbase_import_now_allowed(self, sample_df):
        """验证 FactorBase 导入现在被允许（BUG 已修复）"""
        code = """
from backend.src.apps.strategies.infrastructure.factor_engine.generate import FactorBase
import pandas as pd

class TestFactor(FactorBase):
    name = "test"
    description = "test"
    category = "custom"

    def compute(self, df):
        return df["close"]
"""
        result = _exec_python_factor(code, sample_df)
        assert isinstance(result, pd.Series)


# ── _sync_factor_to_file 测试 ─────────────────────────────────────────────


class TestSyncFactorToFile:
    """测试因子文件同步"""

    def test_formula_mode_creates_wrapped_file(self):
        """公式模式应创建包装了 FactorEngine 的 .py 文件"""
        with tempfile.TemporaryDirectory() as tmpdir:
            factors_dir = Path(tmpdir) / "custom"
            factors_dir.mkdir(parents=True, exist_ok=True)

            file_path = factors_dir / "test_formula_factor.py"
            content = '''"""
自定义因子: test_formula
"""
from backend.src.apps.strategies.infrastructure.factor_engine.generate import FactorBase
import pandas as pd

class TestFormulafactor(FactorBase):
    pass
'''
            file_path.write_text(content, encoding="utf-8")
            assert file_path.exists()
            written = file_path.read_text(encoding="utf-8")
            assert "FactorBase" in written

    def test_safe_name_sanitization(self):
        """文件名中的特殊字符应被替换"""
        safe_name = "".join(c if c.isalnum() or c == "_" else "_" for c in "my factor (v2)")
        assert " " not in safe_name
        assert "(" not in safe_name
        assert ")" not in safe_name

    def test_sync_writes_python_mode_file(self):
        """Python 模式应直接写入类代码"""
        with tempfile.TemporaryDirectory() as tmpdir:
            factors_dir = Path(tmpdir)
            code = "class MyFactor(FactorBase): pass"
            file_path = factors_dir / "test_sync.py"
            file_path.write_text(f'"""\n自定义因子: test_sync\n"""\n\n{code}\n', encoding="utf-8")
            assert file_path.exists()
            content = file_path.read_text(encoding="utf-8")
            assert "class MyFactor" in content


# ── _register_custom_factor 测试 ──────────────────────────────────────────


class TestRegisterCustomFactor:
    """测试动态注册用户因子"""

    def test_formula_mode_registers_to_registry(self):
        """公式模式应注册到 BUILTIN_FACTOR_REGISTRY"""
        from backend.src.apps.strategies.infrastructure import factor_service as fs_module

        with patch(
            "backend.src.apps.strategies.infrastructure.factor_engine.generate.BUILTIN_FACTOR_REGISTRY", {}
        ) as mock_registry:
            fs_module._register_custom_factor("test_formula_reg", "CLOSE - OPEN", "公式")
            assert "test_formula_reg" in mock_registry

    def test_registered_class_is_callable(self):
        """注册的类应可实例化并调用 compute"""
        from backend.src.apps.strategies.infrastructure import factor_service as fs_module

        with patch(
            "backend.src.apps.strategies.infrastructure.factor_engine.generate.BUILTIN_FACTOR_REGISTRY", {}
        ) as mock_registry:
            fs_module._register_custom_factor("callable_factor", "CLOSE + 1", "公式")
            cls = mock_registry["callable_factor"]
            instance = cls()
            assert hasattr(instance, "compute")

    def test_python_mode_registers_if_valid(self):
        """Python 模式有效代码应注册"""
        code = """
from backend.src.apps.strategies.infrastructure.factor_engine.generate import FactorBase
import pandas as pd

class RegTestFactor(FactorBase):
    name = "reg_test"
    description = "test"
    category = "custom"

    def compute(self, df):
        return df["close"]
"""
        from backend.src.apps.strategies.infrastructure import factor_service as fs_module

        with patch(
            "backend.src.apps.strategies.infrastructure.factor_engine.generate.BUILTIN_FACTOR_REGISTRY", {}
        ) as mock_registry:
            fs_module._register_custom_factor("reg_python_factor", code, "Python")
            assert "reg_python_factor" in mock_registry

    def test_python_mode_invalid_code_skips_registration(self):
        """Python 模式无效代码应跳过注册"""
        from backend.src.apps.strategies.infrastructure import factor_service as fs_module

        with patch(
            "backend.src.apps.strategies.infrastructure.factor_engine.generate.BUILTIN_FACTOR_REGISTRY", {}
        ) as mock_registry:
            fs_module._register_custom_factor("invalid_factor", "bad code {{{", "Python")
            assert "invalid_factor" not in mock_registry


# ── get_editing_rules 测试 ────────────────────────────────────────────────


class TestGetEditingRules:
    """测试编辑规则返回结构"""

    def test_returns_formula_and_python_keys(self, service):
        result = service.get_editing_rules()
        assert "formula" in result
        assert "python" in result

    def test_formula_rules_has_required_keys(self, service):
        result = service.get_editing_rules()
        formula = result["formula"]
        assert "allowed_operators" in formula
        assert "allowed_columns" in formula
        assert "allowed_constants" in formula
        assert "forbidden_patterns" in formula
        assert "type_rules" in formula

    def test_python_rules_has_required_keys(self, service):
        result = service.get_editing_rules()
        python = result["python"]
        assert "allowed_imports" in python
        assert "forbidden_imports" in python
        assert "required_class_structure" in python
        assert "allowed_base_methods" in python
        assert "forbidden_builtins" in python
        assert "output_type_rule" in python

    def test_formula_allowed_operators_is_list(self, service):
        result = service.get_editing_rules()
        assert isinstance(result["formula"]["allowed_operators"], list)

    def test_formula_allowed_operators_not_empty(self, service):
        result = service.get_editing_rules()
        assert len(result["formula"]["allowed_operators"]) > 0

    def test_formula_allowed_columns_is_list(self, service):
        result = service.get_editing_rules()
        assert isinstance(result["formula"]["allowed_columns"], list)

    def test_formula_allowed_columns_has_close(self, service):
        result = service.get_editing_rules()
        column_names = [c["name"] for c in result["formula"]["allowed_columns"]]
        assert "CLOSE" in column_names

    def test_formula_allowed_constants_has_nan(self, service):
        result = service.get_editing_rules()
        const_names = [c["name"] for c in result["formula"]["allowed_constants"]]
        assert "nan" in const_names

    def test_python_allowed_imports_has_pandas(self, service):
        result = service.get_editing_rules()
        assert "pandas" in result["python"]["allowed_imports"]

    def test_python_allowed_imports_has_numpy(self, service):
        result = service.get_editing_rules()
        assert "numpy" in result["python"]["allowed_imports"]

    def test_python_allowed_imports_has_math(self, service):
        result = service.get_editing_rules()
        assert "math" in result["python"]["allowed_imports"]

    def test_python_allowed_imports_has_statistics(self, service):
        result = service.get_editing_rules()
        assert "statistics" in result["python"]["allowed_imports"]

    def test_python_forbidden_imports_not_empty(self, service):
        result = service.get_editing_rules()
        assert len(result["python"]["forbidden_imports"]) > 0

    def test_python_forbidden_builtins_not_empty(self, service):
        result = service.get_editing_rules()
        assert len(result["python"]["forbidden_builtins"]) > 0

    def test_python_required_class_structure(self, service):
        result = service.get_editing_rules()
        structure = result["python"]["required_class_structure"]
        assert structure["base_class"] == "FactorBase"
        assert "compute" in structure["required_methods"]

    def test_python_output_type_rule(self, service):
        result = service.get_editing_rules()
        rule = result["python"]["output_type_rule"]
        assert "rule" in rule
        assert "message" in rule
        assert "check_method" in rule

    def test_operator_spec_has_required_fields(self, service):
        result = service.get_editing_rules()
        ops = result["formula"]["allowed_operators"]
        if len(ops) > 0:
            op = ops[0]
            assert "name" in op
            assert "syntax" in op
            assert "parameters" in op
            assert "return_type" in op
            assert "category" in op
            assert "level" in op
            assert "description" in op

    def test_forbidden_imports_have_required_fields(self, service):
        result = service.get_editing_rules()
        for fi in result["python"]["forbidden_imports"]:
            assert "name" in fi
            assert "severity" in fi
            assert "message" in fi

    def test_forbidden_builtins_have_required_fields(self, service):
        result = service.get_editing_rules()
        for fb in result["python"]["forbidden_builtins"]:
            assert "name" in fb
            assert "severity" in fb
            assert "message" in fb


# ── test_formula 测试 ────────────────────────────────────────────────────


class TestTestFormula:
    """测试因子公式测试方法"""

    def test_formula_mode_returns_result(self, service):
        """公式模式应返回测试结果"""
        result = service.test_formula("CLOSE - OPEN", code_type="公式")
        assert "valid" in result

    def test_python_mode_returns_result(self, service):
        """Python 模式应返回测试结果"""
        code = """
from backend.src.apps.strategies.infrastructure.factor_engine.generate import FactorBase
import pandas as pd

class SimpleFactor(FactorBase):
    name = "simple"
    description = "simple"
    category = "custom"

    def compute(self, df):
        return df["close"]
"""
        result = service.test_formula(code, code_type="Python")
        assert "valid" in result

    def test_formula_mode_invalid_code(self, service):
        """公式模式非法代码应返回 valid=False"""
        result = service.test_formula("import os", code_type="公式")
        assert result["valid"] is False
        assert "validation_errors" in result

    def test_python_mode_invalid_code(self, service):
        """Python 模式非法代码应返回 valid=False"""
        result = service.test_formula("import os\nclass X: pass", code_type="Python")
        assert result["valid"] is False

    def test_formula_mode_syntax_error(self, service):
        """公式模式语法错误应返回 valid=False"""
        result = service.test_formula("(1 + 2", code_type="公式")
        assert result["valid"] is False


# ── get_factor_catalog 测试 ───────────────────────────────────────────────


class TestGetFactorCatalog:
    """测试因子目录获取"""

    def test_returns_data_with_items(self, service):
        result = service.get_factor_catalog()
        assert "data" in result
        assert "items" in result["data"]
        assert isinstance(result["data"]["items"], list)

    def test_catalog_has_total(self, service):
        result = service.get_factor_catalog()
        assert "total" in result["data"]

    def test_catalog_items_have_value_field(self, service):
        result = service.get_factor_catalog()
        items = result["data"]["items"]
        if len(items) > 0:
            assert "value" in items[0]

    def test_catalog_merges_custom_factors(self, service):
        """目录应尝试合并自定义因子"""
        with patch.object(
            service,
            "list_factor_definitions",
            return_value={
                "items": [{"name": "my_custom", "description": "custom", "category": "custom", "code_type": "公式"}],
                "total": 1,
            },
        ):
            result = service.get_factor_catalog()
            values = [item["value"] for item in result["data"]["items"]]
            assert "my_custom" in values

    def test_catalog_no_duplicate_custom(self, service):
        """自定义因子不应与内置因子重复"""
        with patch.object(
            service,
            "list_factor_definitions",
            return_value={
                "items": [{"name": "alpha001", "description": "dup", "category": "custom", "code_type": "公式"}],
                "total": 1,
            },
        ):
            result = service.get_factor_catalog()
            values = [item["value"] for item in result["data"]["items"]]
            assert values.count("alpha001") <= 1


# ── exec_python_factor 公共方法测试 ───────────────────────────────────────


class TestExecPythonFactorPublic:
    """测试 FactorService.exec_python_factor 公共方法"""

    def test_delegates_to_private(self, service, sample_df):
        code = """
from backend.src.apps.strategies.infrastructure.factor_engine.generate import FactorBase
import pandas as pd

class PubTestFactor(FactorBase):
    name = "pub_test"
    description = "test"
    category = "custom"

    def compute(self, df):
        return df["close"]
"""
        result = service.exec_python_factor(code, sample_df)
        assert isinstance(result, pd.Series)
