"""
因子服务 — 因子执行器 + 同步 + 注册
====================================
从 factor_service.py 提取的 _exec_python_factor / _sync_factor_to_file / _register_custom_factor。
"""

from __future__ import annotations

import logging
import statistics
from pathlib import Path

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# 因子引擎导入路径（迁移过渡期常量）
# P4 迁移 factor_engine 到 src/apps/strategies/infrastructure/ 后只需修改此处
# ---------------------------------------------------------------------------
_FACTOR_ENGINE_IMPORT_PATH = "backend.src.apps.strategies.infrastructure.factor_engine"


def exec_python_factor(code: str, df: pd.DataFrame) -> pd.Series:
    """安全执行 Python 模式因子代码，返回 pd.Series"""
    from backend.src.apps.strategies.infrastructure.factor_engine.generate import FactorBase, check_class_code

    # 1. AST 安全校验
    check_class_code(code)

    # 2. 构建受限 namespace
    _FORBIDDEN_BUILTINS = {"exec", "eval", "open", "globals", "locals", "compile", "breakpoint", "input"}
    _REQUIRED_DUNDER_BUILTINS = {"__build_class__", "__name__", "__import__"}
    safe_builtins = {
        k: __builtins__[k] if isinstance(__builtins__, dict) else getattr(__builtins__, k)
        for k in (set(dir(__builtins__)) if not isinstance(__builtins__, dict) else set(__builtins__.keys()))
        if k not in _FORBIDDEN_BUILTINS and (not k.startswith("_") or k in _REQUIRED_DUNDER_BUILTINS)
    }

    _original_import = __builtins__["__import__"] if isinstance(__builtins__, dict) else __builtins__.__import__
    from backend.src.apps.strategies.infrastructure.factor_engine.generate.ast_sandbox import _ALLOWED_PYTHON_IMPORTS

    def _safe_import(name: str, *args, **kwargs):
        allowed = any(name == m or name.startswith(m + ".") for m in _ALLOWED_PYTHON_IMPORTS)
        if not allowed:
            raise ImportError(f"禁止导入模块: {name}，允许的模块: {', '.join(sorted(_ALLOWED_PYTHON_IMPORTS))}")
        return _original_import(name, *args, **kwargs)

    safe_builtins["__import__"] = _safe_import

    safe_namespace = {
        "__builtins__": safe_builtins,
        "FactorBase": FactorBase,
        "pd": pd,
        "numpy": np,
        "np": np,
        "math": __import__("math"),
        "statistics": statistics,
    }

    # 3. 执行类定义
    try:
        exec(code, safe_namespace)  # noqa: S102
    except Exception as e:
        raise RuntimeError(f"因子类加载失败: {e}") from e

    # 4. 找到 FactorBase 子类
    factor_class = None
    for obj_name, obj in safe_namespace.items():
        if isinstance(obj, type) and issubclass(obj, FactorBase) and obj is not FactorBase:
            factor_class = obj
            break

    if factor_class is None:
        raise RuntimeError("未找到 FactorBase 子类定义")

    # 5. 实例化并执行 compute
    try:
        instance = factor_class()
        result = instance.compute(df)
    except Exception as e:
        raise RuntimeError(f"因子计算失败: {e}") from e

    # 6. 输出校验
    if not isinstance(result, pd.Series):
        raise TypeError(f"compute() 必须返回 pd.Series，实际返回 {type(result).__name__}")
    if len(result) != len(df):
        raise ValueError(f"结果长度不匹配: 期望 {len(df)}，实际 {len(result)}")

    return result.astype(float)


def sync_factor_to_file(name: str, code: str, code_type: str, category: str, description: str) -> str:
    """将因子定义同步为 .py 文件到统一因子目录 backend/factors/custom/"""
    factors_dir = Path(__file__).parent.parent.parent / "factors" / "custom"
    factors_dir.mkdir(parents=True, exist_ok=True)

    safe_name = "".join(c if c.isalnum() or c == "_" else "_" for c in name)
    file_path = factors_dir / f"{safe_name}.py"

    if code_type == "Python":
        file_content = (
            f"# name: {name}\n"
            f"# label: {name}\n"
            f"# category: {category}\n"
            f"# description: {description}\n"
            f"# code_type: Python\n"
            f"# implemented: true\n"
            f'\n"""\n自定义因子: {name}\n分类: {category}\n描述: {description}\n"""\n\n{code}\n'
        )
    else:
        file_content = (
            f"# name: {name}\n"
            f"# label: {name}\n"
            f"# category: {category}\n"
            f"# description: {description}\n"
            f"# formula: {code}\n"
            f"# code_type: 公式\n"
            f"# implemented: true\n"
            f'\n"""\n自定义因子: {name}\n分类: {category}\n描述: {description}\n"""\n'
            f"from {_FACTOR_ENGINE_IMPORT_PATH}.generate import FactorBase\n"
            f"import pandas as pd\n\n\n"
            f"class {safe_name.title().replace('_', '')}(FactorBase):\n"
            f'    """{description}"""\n'
            f'    name = "{name}"\n'
            f'    description = "{description}"\n'
            f'    category = "{category}"\n\n'
            f"    def compute(self, df: pd.DataFrame) -> pd.Series:\n"
            f"        from {_FACTOR_ENGINE_IMPORT_PATH}.generate.formula_engine import FormulaEngine\n"
            f"        engine = FormulaEngine()\n"
            f'        return engine.eval(df, """{code}""")\n'
        )
    file_path.write_text(file_content, encoding="utf-8")
    logger.info("[FactorService] 因子文件已同步到统一目录: %s", file_path)

    try:
        from backend.src.apps.strategies.infrastructure.factors import get_unified_registry

        get_unified_registry().register_custom(
            name=name,
            label=name,
            description=description,
            category=category,
            formula=code if code_type != "Python" else "",
            code_type=code_type,
            file_path=str(file_path),
        )
    except Exception as e:
        logger.debug("[FactorService] 统一注册表同步失败: %s", e)

    return str(file_path)


def register_custom_factor(name: str, code: str, code_type: str) -> None:
    """动态注册用户因子到 BUILTIN_FACTOR_REGISTRY"""
    from backend.src.apps.strategies.infrastructure.factor_engine.generate import BUILTIN_FACTOR_REGISTRY, FactorBase

    key = name.strip().lower()

    if code_type == "Python":
        try:
            from backend.src.apps.strategies.infrastructure.factor_engine.generate import check_class_code

            check_class_code(code)
            exec_python_factor(code, pd.DataFrame({"close": [1.0]}))

            class _DynamicFactor(FactorBase):  # type: ignore[misc]
                _code = code
                name = key  # type: ignore[assignment]
                description = f"自定义Python因子: {name}"
                category = "custom"

                def compute(self, df: pd.DataFrame) -> pd.Series:
                    return exec_python_factor(self._code, df)

            BUILTIN_FACTOR_REGISTRY[key] = _DynamicFactor
        except Exception as e:
            logger.warning("[FactorService] Python因子动态注册跳过: %s", e)
    else:

        class _FormulaFactor(FactorBase):  # type: ignore[misc]
            _formula = code
            name = key  # type: ignore[assignment]
            description = f"自定义公式因子: {name}"
            category = "custom"

            def compute(self, df: pd.DataFrame) -> pd.Series:
                from backend.src.apps.strategies.infrastructure.factor_engine.generate.formula_engine import (
                    FormulaEngine,
                )

                engine = FormulaEngine()
                return engine.eval(df, self._formula)

        BUILTIN_FACTOR_REGISTRY[key] = _FormulaFactor

    logger.info("[FactorService] 因子已动态注册: %s", key)
