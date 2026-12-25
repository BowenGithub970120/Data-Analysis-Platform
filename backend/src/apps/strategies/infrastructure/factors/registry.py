"""
统一因子注册表 + 自动发现
========================

启动时扫描 backend/src/apps/strategies/infrastructure/factors/{builtin,alpha101,alpha191,custom}/ 下的 .py 文件，
自动注册所有因子到统一注册表。支持：
  - 按需加载（不一次性导入所有因子类）
  - 元数据缓存（因子目录从文件头注释 + 类属性提取）
  - 计算委托（找到因子后调用其 compute() 方法）

设计原则：
  - 每个因子一个 .py 文件，文件名即因子 ID
  - 因子类必须继承 FactorBase
  - 自定义因子也可以是纯公式（由 FormulaEngine 执行）
"""

from __future__ import annotations

import importlib.util
import logging
import re
import threading
import time
from pathlib import Path
from typing import Any

import pandas as pd

logger = logging.getLogger(__name__)

# ── 因子目录根 ────────────────────────────────────────────────────────────────

FACTORS_ROOT = Path(__file__).resolve().parent

# 子目录 → 因子来源标签
FACTOR_SOURCES = {
    "builtin": "内置因子",
    "alpha101": "Alpha101",
    "alpha191": "Alpha191",
    "custom": "自定义因子",
}


# ── 因子元数据 ────────────────────────────────────────────────────────────────


class FactorMeta:
    """因子元数据（从 .py 文件头 + 类属性提取）"""

    __slots__ = (
        "name",
        "label",
        "description",
        "category",
        "source",
        "implemented",
        "formula",
        "file_path",
        "code_type",
    )

    def __init__(
        self,
        name: str,
        label: str = "",
        description: str = "",
        category: str = "custom",
        source: str = "",
        implemented: bool = True,
        formula: str = "",
        file_path: str = "",
        code_type: str = "Python",
    ):
        self.name = name
        self.label = label or name
        self.description = description
        self.category = category
        self.source = source
        self.implemented = implemented
        self.formula = formula
        self.file_path = file_path
        self.code_type = code_type

    def to_dict(self) -> dict[str, Any]:
        return {
            "value": self.name,
            "label": self.label,
            "description": self.description,
            "category": self.category,
            "source": self.source,
            "implemented": self.implemented,
            "formula": self.formula,
            "code_type": self.code_type,
        }


# ── 统一注册表 ────────────────────────────────────────────────────────────────


class UnifiedFactorRegistry:
    """
    统一因子注册表 — 单一事实来源

    启动时扫描所有因子文件，注册元数据；按需加载因子类。
    """

    def __init__(self) -> None:
        self._meta: dict[str, FactorMeta] = {}  # name → FactorMeta
        self._class_cache: dict[str, type] = {}  # name → FactorBase 子类
        self._loaded = False

    # ── 扫描 & 注册 ──────────────────────────────────────────────────────────

    def discover(self) -> None:
        """扫描所有因子目录，注册元数据。幂等操作，重复调用只刷新。"""
        if self._loaded:
            return

        for subdir, source_label in FACTOR_SOURCES.items():
            dir_path = FACTORS_ROOT / subdir
            if not dir_path.is_dir():
                continue
            self._scan_directory(dir_path, subdir, source_label)

        # 追加 alpha_factors 元数据（alpha001-191 的公式描述，不加载实现）
        self._import_alpha_metadata()

        self._loaded = True
        logger.info(
            "[UnifiedFactorRegistry] 发现 %d 个因子: %s",
            len(self._meta),
            ", ".join(f"{k}({v.source})" for k, v in sorted(self._meta.items())[:10]),
        )

    def _scan_directory(self, dir_path: Path, source: str, source_label: str) -> None:
        """扫描单个目录，提取因子元数据。"""
        for py_file in sorted(dir_path.glob("*.py")):
            if py_file.name.startswith("_") or py_file.name == "__init__.py":
                continue
            factor_name = py_file.stem  # 文件名即因子 ID
            meta = self._extract_meta_from_file(py_file, factor_name, source, source_label)
            if meta is not None:
                # 不覆盖已注册的同名因子（builtin 优先级最高）
                if factor_name not in self._meta:
                    self._meta[factor_name] = meta

    def _extract_meta_from_file(
        self, py_file: Path, factor_name: str, source: str, source_label: str
    ) -> FactorMeta | None:
        """从 .py 文件提取因子元数据（不导入模块，纯文本解析）。"""
        try:
            content = py_file.read_text(encoding="utf-8")
        except Exception as _exc:
            logger.exception("Suppressed error in registry")
            return None

        if not content.strip():
            return None

        # 解析文件头注释中的元数据
        # 格式示例：
        #   # name: momentum_1d
        #   # label: 1日动量
        #   # category: momentum
        #   # description: 1日动量因子
        #   # formula: (CLOSE - REF(CLOSE, 1)) / REF(CLOSE, 1)
        #   # code_type: Python
        #   # implemented: true
        meta_kwargs: dict[str, Any] = {
            "name": factor_name,
            "source": source_label,
            "file_path": str(py_file),
        }

        for line in content.split("\n"):
            m = re.match(r"^#\s*(name|label|category|description|formula|code_type|implemented)\s*:\s*(.+)$", line)
            if m:
                key, val = m.group(1), m.group(2).strip()
                if key == "implemented":
                    meta_kwargs[key] = val.lower() in ("true", "yes", "1")
                else:
                    meta_kwargs[key] = val

        # 如果文件头没提供 name，用文件名
        if "label" not in meta_kwargs:
            meta_kwargs["label"] = meta_kwargs.get("name", factor_name)

        return FactorMeta(**meta_kwargs)

    def _import_alpha_metadata(self) -> None:
        """从 alpha_factors 元数据包导入 Alpha101/191 因子公式描述。

        使用 importlib.import_module 正确加载包（处理相对导入），
        而非直接加载 .py 文件（会因为相对导入失败）。
        当 alpha011-101 / alpha102-191 的 .py 文件不存在时，
        这些因子通过元数据注册，由 FormulaEngine 按公式计算。
        """
        # 带重试的 alpha 元数据导入：最多 3 次（首次 + 2 次重试），间隔 1s
        last_exc: Exception | None = None
        for attempt in range(3):
            try:
                from backend.src.apps.market_data.infrastructure.easyxt.core.alpha_factors.metadata import (
                    ALL_FACTORS_METADATA,
                )

                all_meta: dict[str, dict] = ALL_FACTORS_METADATA
                for key, info in all_meta.items():
                    if key in self._meta:
                        continue  # 已有实现文件（手写 alpha001-010）优先
                    formula = info.get("formula", "")
                    if not formula:
                        continue  # 无公式的不注册
                    num = int(key.replace("alpha", "")) if key.startswith("alpha") else 0
                    self._meta[key] = FactorMeta(
                        name=key,
                        label=info.get("name", key),
                        description=info.get("description", info.get("logic", "")),
                        category=info.get("category", "mixed"),
                        source="Alpha191" if num > 101 else "Alpha101",
                        implemented=True,
                        formula=formula,
                        code_type="公式",
                    )
                last_exc = None
                break
            except Exception as e:
                last_exc = e
                logger.warning(
                    "[UnifiedFactorRegistry] Alpha 元数据导入第 %d 次失败: %s",
                    attempt + 1,
                    e,
                )
                if attempt < 2:
                    time.sleep(1.0)

        if last_exc is not None:
            logger.warning(
                "[UnifiedFactorRegistry] Alpha 元数据导入连续 3 次失败，降级缓存: %s",
                last_exc,
            )

    # ── 查询 ─────────────────────────────────────────────────────────────────

    def get_catalog(self) -> list[dict[str, Any]]:
        """返回全量因子目录。"""
        self.discover()
        return [meta.to_dict() for meta in self._meta.values()]

    def get_factor_meta(self, name: str) -> FactorMeta | None:
        """获取单个因子元数据。"""
        self.discover()
        return self._meta.get(name)

    def list_names(self) -> list[str]:
        """列出所有因子名称。"""
        self.discover()
        return sorted(self._meta.keys())

    def list_implemented(self) -> list[str]:
        """列出所有已实现的因子名称。"""
        self.discover()
        return sorted(k for k, v in self._meta.items() if v.implemented)

    # ── 因子计算 ─────────────────────────────────────────────────────────────

    def compute(self, factor_name: str, df: pd.DataFrame) -> pd.Series | None:
        """计算指定因子，返回 pd.Series。"""
        self.discover()
        meta = self._meta.get(factor_name)
        if meta is None:
            logger.warning("[UnifiedFactorRegistry] 未注册因子: %s", factor_name)
            return None

        # ① 尝试从文件加载 FactorBase 子类
        if meta.file_path and Path(meta.file_path).exists():
            cls = self._load_factor_class(factor_name, meta.file_path)
            if cls is not None:
                try:
                    instance = cls()
                    result = instance.compute(df)
                    if isinstance(result, pd.Series):
                        return result.astype(float)
                except Exception as e:
                    logger.warning("[UnifiedFactorRegistry] 因子 %s 计算失败: %s", factor_name, e)

        # ② 公式模式（FormulaEngine）
        if meta.formula and meta.code_type == "公式":
            try:
                from backend.src.apps.strategies.infrastructure.factor_engine.generate.formula_engine import (
                    FormulaEngine,
                )

                engine = FormulaEngine()
                result = engine.eval(df, meta.formula)
                if isinstance(result, pd.Series):
                    return result.astype(float)
            except Exception as e:
                logger.warning("[UnifiedFactorRegistry] 公式因子 %s 计算失败: %s", factor_name, e)

        # ③ 回退到旧架构（兼容期）
        return self._fallback_compute(factor_name, df)

    def _load_factor_class(self, name: str, file_path: str) -> type | None:
        """按需加载因子类（带缓存）。"""
        if name in self._class_cache:
            return self._class_cache[name]

        try:
            spec = importlib.util.spec_from_file_location(f"factors.{name}", file_path)
            if spec is None or spec.loader is None:
                return None
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)

            # 查找 FactorBase 子类
            from backend.src.apps.strategies.infrastructure.factor_engine.generate import FactorBase

            for attr_name in dir(mod):
                obj = getattr(mod, attr_name)
                if isinstance(obj, type) and issubclass(obj, FactorBase) and obj is not FactorBase:
                    self._class_cache[name] = obj
                    return obj
        except Exception as e:
            logger.debug("[UnifiedFactorRegistry] 加载因子类 %s 失败: %s", name, e)

        return None

    def _fallback_compute(self, factor_name: str, df: pd.DataFrame) -> pd.Series | None:
        """回退到旧架构（factor_engine + alphalens + DB）。"""
        name = factor_name.strip().lower()

        # ① factor_engine BUILTIN_FACTOR_REGISTRY
        try:
            from backend.src.apps.strategies.infrastructure.factor_engine.generate import BUILTIN_FACTOR_REGISTRY

            if name in BUILTIN_FACTOR_REGISTRY:
                cls = BUILTIN_FACTOR_REGISTRY[name]
                instance = cls()
                result = instance.compute(df)
                if isinstance(result, pd.Series):
                    return result.astype(float)
        except Exception as e:
            logger.debug("[UnifiedFactorRegistry] fallback BUILTIN: %s", e)

        # ② alphalens 内置
        try:
            from backend.src.shared.core.alphalens_engine import compute_builtin_factor

            result = compute_builtin_factor(df, factor_name)
            if isinstance(result, pd.Series):
                return result.astype(float)
        except Exception as e:
            logger.debug("[UnifiedFactorRegistry] fallback alphalens: %s", e)

        # ③ 用户自定义（DB）
        try:
            from backend.src.apps.strategies.infrastructure.factor_engine.models.factor_definition import (
                FactorDefinition,
            )
            from backend.src.db.engine import get_sync_session

            with get_sync_session() as session:
                row = session.query(FactorDefinition).filter(FactorDefinition.name == factor_name).first()
                if row is not None:
                    code = row.code or ""
                    code_type = row.code_type or "公式"
                    if code_type == "公式" and code:
                        from backend.src.apps.strategies.infrastructure.factor_engine.generate.formula_engine import (
                            FormulaEngine,
                        )

                        engine = FormulaEngine()
                        result = engine.eval(df, code)
                        if isinstance(result, pd.Series):
                            return result.astype(float)
                    elif code_type == "Python" and code:
                        from backend.src.apps.strategies.infrastructure.factor_service import _exec_python_factor

                        result = _exec_python_factor(code, df)
                        if isinstance(result, pd.Series):
                            return result.astype(float)
        except Exception as e:
            logger.debug("[UnifiedFactorRegistry] fallback DB: %s", e)

        return None

    # ── 动态注册（Monaco 创建的因子） ────────────────────────────────────────

    def register_custom(
        self,
        name: str,
        label: str = "",
        description: str = "",
        category: str = "custom",
        formula: str = "",
        code_type: str = "公式",
        file_path: str = "",
    ) -> None:
        """动态注册一个自定义因子（Monaco 编辑器保存时调用）。"""
        self.discover()
        self._meta[name] = FactorMeta(
            name=name,
            label=label or name,
            description=description,
            category=category,
            source="自定义因子",
            implemented=True,
            formula=formula,
            file_path=file_path,
            code_type=code_type,
        )
        # 清除类缓存（可能更新了实现）
        self._class_cache.pop(name, None)
        logger.info("[UnifiedFactorRegistry] 注册自定义因子: %s", name)

    def unregister(self, name: str) -> None:
        """取消注册因子。"""
        self._meta.pop(name, None)
        self._class_cache.pop(name, None)

    # ── 统计 ─────────────────────────────────────────────────────────────────

    def stats(self) -> dict[str, Any]:
        """返回注册表统计信息。"""
        self.discover()
        by_source: dict[str, int] = {}
        implemented = 0
        for meta in self._meta.values():
            by_source[meta.source] = by_source.get(meta.source, 0) + 1
            if meta.implemented:
                implemented += 1
        return {
            "total": len(self._meta),
            "implemented": implemented,
            "by_source": by_source,
        }


# ── 单例 ─────────────────────────────────────────────────────────────────────

_registry: UnifiedFactorRegistry | None = None
_registry_lock = threading.Lock()


def get_unified_registry() -> UnifiedFactorRegistry:
    """获取统一因子注册表单例（线程安全，避免并发重入初始化）。"""
    global _registry
    if _registry is None:
        with _registry_lock:
            if _registry is None:
                _registry = UnifiedFactorRegistry()
    return _registry


# ── 便捷函数 ─────────────────────────────────────────────────────────────────


def compute_factor(factor_name: str, df: pd.DataFrame) -> pd.Series | None:
    """计算指定因子"""
    return get_unified_registry().compute(factor_name, df)


def get_factor_catalog() -> list[dict[str, Any]]:
    """获取全量因子目录"""
    return get_unified_registry().get_catalog()
