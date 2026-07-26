"""
Insight 预测模型基类 & 自动发现注册器

设计目标：新增模型只需创建 1 个文件，设置 auto_register = True，
无需修改 constants.py / models.py / 其他任何文件。

架构模式与 Sktime 的 BaseSktimeModel 保持一致。
"""

from __future__ import annotations

import inspect
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from importlib import import_module
from pathlib import Path
from typing import Any

import pandas as pd

from .constants import ModelResult

logger = logging.getLogger(__name__)


# ── 模型信息注册条目 ──────────────────────────────────────────────────────────
@dataclass
class RegisteredInsightModel:
    key: str
    label: str
    category: str
    description: str
    uses_autoregression: bool
    requires_exogenous: str  # 需要的外部特征列名（空字符串表示不需要）
    auto_register: bool = True
    model_cls: type[BaseInsightModel] | None = None
    scenario_tags: list[str] = field(default_factory=list)
    preferred_sample_range: dict[str, int] = field(default_factory=dict)
    recommended_for: list[str] = field(default_factory=list)
    quick_start_params: dict[str, Any] = field(default_factory=dict)
    lifecycle: str = "stable"  # stable | experimental | deprecated
    deprecated_since: str | None = None  # 废弃起始版本（如 "v1.1"）
    successor: str | None = None  # 推荐替代模型 key


# ── 抽象基类 ──────────────────────────────────────────────────────────────────
class BaseInsightModel(ABC):
    """所有 Insight 预测模型的基类。

    子类必须设置:
        model_key: str      -- 英文唯一标识（如 "autoregressive"）
        label: str          -- 中文显示名（如 "季节性朴素"）
        category: str       -- 分类（如 "baseline", "regression", "ensemble"）
        uses_autoregression: bool
        auto_register: bool -- 设为 True 以自动发现注册

    子类必须实现:
        backtest(monthly_df, target_col, runtime_config) -> ModelResult
        forecast_iter(values, model_result, horizon, runtime_config) -> float  (单步)
    """

    model_key: str = "base"
    label: str = "Base"
    category: str = "general"
    description: str = ""
    uses_autoregression: bool = False
    requires_exogenous: str = ""  # e.g. "arrive_actual"
    auto_register: bool = False
    scenario_tags: list[str] = []  # e.g. ["short_term", "seasonal", "low_volatility"]
    preferred_sample_range: dict[str, int] = {}  # e.g. {"min": 24, "max": 120}
    recommended_for: list[str] = []  # e.g. ["total_import", "beef_arrive"]
    quick_start_params: dict[str, Any] = {}  # 默认参数快照
    lifecycle: str = "stable"  # stable | experimental | deprecated
    deprecated_since: str | None = None  # 废弃起始版本
    successor: str | None = None  # 推荐替代模型 key

    @classmethod
    def get_param_schema(cls) -> dict[str, Any]:
        """返回模型参数的结构化描述（与 Sktime 同构）。"""
        return {"groups": []}  # 默认空，子类覆盖

    @classmethod
    def get_model_info(cls) -> dict[str, Any]:
        return {
            "key": cls.model_key,
            "label": cls.label,
            "category": cls.category,
            "description": cls.description,
            "uses_autoregression": cls.uses_autoregression,
            "requires_exogenous": cls.requires_exogenous,
            "scenario_tags": cls.scenario_tags,
            "preferred_sample_range": cls.preferred_sample_range,
            "recommended_for": cls.recommended_for,
            "quick_start_params": cls.quick_start_params,
            "lifecycle": cls.lifecycle,
            "deprecated_since": cls.deprecated_since,
            "successor": cls.successor,
        }

    @abstractmethod
    def backtest(
        self,
        monthly_df: pd.DataFrame,
        target_col: str,
        runtime_config: dict[str, Any],
    ) -> ModelResult:
        """执行回测，返回 ModelResult。"""
        ...

    @abstractmethod
    def forecast_step(
        self,
        values: list[float],
        model_result: ModelResult,
        runtime_config: dict[str, Any],
        monthly_df: pd.DataFrame,
    ) -> float:
        """给定已有值序列和回测结果，返回下一步预测值。

        values: 到当前为止的序列（含历史+已预测的步）
        model_result: 回测阶段的 ModelResult（含 diagnostics）
        runtime_config: 运行时参数
        monthly_df: 原始月度数据（用于提取外生变量）
        """
        ...

    def is_eligible(
        self,
        monthly_df: pd.DataFrame,
        target_col: str,
        runtime_config: dict[str, Any],
    ) -> bool:
        """判断当前数据是否满足该模型的运行条件。默认 True，子类可覆盖。"""
        return True

    # ── 迭代预测新接口（三分类策略） ──────────────────────────────────────────

    def forecast_direct(
        self,
        original_values: list[float],
        model: Any,
        runtime_config: dict[str, Any],
        monthly_df: pd.DataFrame,
        horizon: int,
    ) -> list[float]:
        """A 类（arima/bridge）：一次性外推 horizon 步。

        默认回退到递归预测（子类应 override 以实现真正的一次性外推）。
        """
        return self._fallback_recursive(original_values, model, runtime_config, monthly_df, horizon)

    def train_once(
        self,
        original_values: list[float],
        model: Any,
        runtime_config: dict[str, Any],
        monthly_df: pd.DataFrame,
    ) -> Any:
        """B 类（ml/feature_regression/seasonal_regression/residual_regression/autoregressive）：
        仅用真实历史值训练一次，返回训练结果（供 predict_step 使用）。

        默认返回 None（子类 override）。
        """
        return None

    def predict_step(
        self,
        values: list[float],
        model: Any,
        runtime_config: dict[str, Any],
        monthly_df: pd.DataFrame,
        trained: Any,
    ) -> float:
        """B 类：基于已训练模型预测一步（不 retrain）。

        默认回退到 forecast_step（子类 override）。
        """
        return self.forecast_step(values, model, runtime_config, monthly_df)

    def _fallback_recursive(
        self,
        original_values: list[float],
        model: Any,
        runtime_config: dict[str, Any],
        monthly_df: pd.DataFrame,
        horizon: int,
    ) -> list[float]:
        """回退到逐步递归预测。"""
        values = list(original_values)
        outputs: list[float] = []
        for _ in range(horizon):
            forecast = self.forecast_step(values, model, runtime_config, monthly_df)
            outputs.append(float(forecast))
            values.append(float(forecast))
        return outputs


# ── 自动发现注册器 ────────────────────────────────────────────────────────────
class InsightRegistry:
    def __init__(self) -> None:
        self._models: dict[str, RegisteredInsightModel] = {}
        self._discovered = False

    def register(self, model_cls: type[BaseInsightModel]) -> type[BaseInsightModel]:
        info = model_cls.get_model_info()
        self._models[info["key"]] = RegisteredInsightModel(
            key=info["key"],
            label=info["label"],
            category=info.get("category", "general"),
            description=info.get("description", ""),
            uses_autoregression=bool(info.get("uses_autoregression", False)),
            requires_exogenous=info.get("requires_exogenous", ""),
            auto_register=True,
            model_cls=model_cls,
            scenario_tags=info.get("scenario_tags", []),
            preferred_sample_range=info.get("preferred_sample_range", {}),
            recommended_for=info.get("recommended_for", []),
            quick_start_params=info.get("quick_start_params", {}),
            lifecycle=info.get("lifecycle", "stable"),
            deprecated_since=info.get("deprecated_since"),
            successor=info.get("successor"),
        )
        return model_cls

    def autodiscover(self) -> None:
        if self._discovered:
            return
        # 模型实现位于 infrastructure/models/ 目录（从 domain/ 向上回到 market_insight/ 再进入 infrastructure/models）
        models_dir = Path(__file__).resolve().parent.parent / "infrastructure" / "models"
        if not models_dir.exists():
            self._discovered = True
            return
        # 跳过基类、__init__、私有模块以及工具模块（避免 GenericAlias 等被误识别）
        _SKIP_STEMS = {"__init__", "base", "diagnostics_coefficients"}
        for file in models_dir.glob("*.py"):
            if file.stem.startswith("_") or file.stem in _SKIP_STEMS:
                continue
            try:
                module = import_module(f"backend.src.apps.market_insight.infrastructure.models.{file.stem}")
            except ModuleNotFoundError as exc:
                logger.warning("Skip insight model module %s (missing dependency): %s", file.stem, exc)
                continue
            except Exception as exc:
                logger.exception("Failed to import insight model module %s: %s", file.stem, exc)
                continue
            for attr_name, attr in vars(module).items():
                # inspect.isclass 严格只识别真正的类，不会把 types.GenericAlias
                # （如 dict[str, Any]）误判为 type，从而避免 issubclass 抛 TypeError。
                if not inspect.isclass(attr):
                    continue
                if attr is BaseInsightModel:
                    continue
                try:
                    if not issubclass(attr, BaseInsightModel):
                        continue
                except TypeError as exc:
                    logger.warning(
                        "Skip non-class object %s.%s in autodiscover: %s",
                        file.stem,
                        attr_name,
                        exc,
                    )
                    continue
                if getattr(attr, "auto_register", False):
                    self.register(attr)
        self._discovered = True

    def list_models(self) -> list[RegisteredInsightModel]:
        self.autodiscover()
        return sorted(self._models.values(), key=lambda m: (m.category, m.label))

    def get(self, model_key: str) -> RegisteredInsightModel:
        self.autodiscover()
        if model_key not in self._models:
            raise KeyError(f"Insight model not found: {model_key}")
        return self._models[model_key]

    def get_schema(self, model_key: str) -> dict[str, Any]:
        """返回指定模型的参数 schema。"""
        entry = self.get(model_key)
        return entry.model_cls.get_param_schema()

    def build(self, model_key: str) -> BaseInsightModel:
        entry = self.get(model_key)
        if entry.model_cls is None:
            raise ValueError(f"Insight model {model_key} has no class registered")
        return entry.model_cls()

    def get_name_map(self) -> dict[str, str]:
        """返回 key→label 映射，向后兼容 MODEL_NAME_MAP。"""
        self.autodiscover()
        return {m.key: m.label for m in self._models.values()}

    def get_label_to_key_map(self) -> dict[str, str]:
        """返回 label→key 反向映射，用于中文标签反查模型 key。"""
        self.autodiscover()
        return {m.label: m.key for m in self._models.values()}

    def get_meta_map(self) -> dict[str, dict[str, Any]]:
        """返回 label→meta 映射，向后兼容 MODEL_META。"""
        self.autodiscover()
        return {
            m.label: {"family": m.category, "uses_autoregression": m.uses_autoregression} for m in self._models.values()
        }

    def get_eligible_models(
        self,
        monthly_df: pd.DataFrame,
        target_col: str,
        runtime_config: dict[str, Any],
    ) -> list[str]:
        """返回当前数据条件下可用的模型 key 列表。"""
        self.autodiscover()
        eligible = []
        for entry in self._models.values():
            if entry.model_cls is None:
                continue
            instance = entry.model_cls()
            if instance.is_eligible(monthly_df, target_col, runtime_config):
                eligible.append(entry.key)
        return eligible


# ── 全局单例 ──────────────────────────────────────────────────────────────────
insight_registry = InsightRegistry()


def register_insight_model(model_cls: type[BaseInsightModel]) -> type[BaseInsightModel]:
    """便捷装饰器，用于手动注册。"""
    return insight_registry.register(model_cls)


def get_insight_name_map() -> dict[str, str]:
    """从注册器获取 key→label 映射（含 auto/recommended 外的所有注册模型）。"""
    return insight_registry.get_name_map()


def build_available_models() -> list[dict[str, str]]:
    """从注册器构建可用模型列表，替代硬编码 MODEL_NAME_MAP。"""
    model_entries = insight_registry.list_models()
    return [
        {"label": "自动优选", "value": "auto"},
        {"label": "系统推荐", "value": "recommended"},
        *[{"label": m.label, "value": m.key} for m in model_entries],
    ]
