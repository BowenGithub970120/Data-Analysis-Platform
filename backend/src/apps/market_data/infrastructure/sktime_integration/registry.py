from __future__ import annotations

import logging
from dataclasses import dataclass, field
from importlib import import_module
from pathlib import Path

from backend.src.apps.market_data.infrastructure.sktime_models.base import BaseSktimeModel

logger = logging.getLogger(__name__)


@dataclass
class RegisteredSktimeModel:
    key: str
    label: str
    category: str
    description: str
    supports_auto_tune: bool
    supports_exogenous: bool
    model_cls: type[BaseSktimeModel]
    recommended_for: list[str] = field(default_factory=list)
    quick_start_params: dict[str, object] = field(default_factory=dict)


class SktimeRegistry:
    def __init__(self) -> None:
        self._models: dict[str, RegisteredSktimeModel] = {}
        self._discovered = False

    def register(self, model_cls: type[BaseSktimeModel]) -> type[BaseSktimeModel]:
        info = model_cls.get_model_info()
        self._models[info["key"]] = RegisteredSktimeModel(
            key=info["key"],
            label=info["label"],
            category=info.get("category", "general"),
            description=info.get("description", ""),
            supports_auto_tune=bool(info.get("supports_auto_tune", True)),
            supports_exogenous=bool(info.get("supports_exogenous", False)),
            recommended_for=list(info.get("recommended_for", [])),
            quick_start_params=dict(info.get("quick_start_params", {})),
            model_cls=model_cls,
        )
        return model_cls

    def autodiscover(self) -> None:
        if self._discovered:
            return
        models_dir = Path(__file__).resolve().parents[1] / "sktime_models"
        for file in models_dir.glob("*.py"):
            if file.stem.startswith("_") or file.stem in {"__init__", "base"}:
                continue
            try:
                module = import_module(f"backend.src.apps.market_data.infrastructure.sktime_models.{file.stem}")
            except ModuleNotFoundError as exc:
                logger.warning("Skip sktime model module %s because dependency is missing: %s", file.stem, exc)
                continue
            except Exception as exc:
                logger.exception("Failed to import sktime model module %s: %s", file.stem, exc)
                continue
            for attr in vars(module).values():
                if (
                    isinstance(attr, type)
                    and issubclass(attr, BaseSktimeModel)
                    and attr is not BaseSktimeModel
                    and getattr(attr, "auto_register", False)
                ):
                    self.register(attr)
        self._discovered = True

    def list_models(self) -> list[RegisteredSktimeModel]:
        self.autodiscover()
        return sorted(self._models.values(), key=lambda item: (item.category, item.label))

    def get(self, model_key: str) -> RegisteredSktimeModel:
        self.autodiscover()
        if model_key not in self._models:
            raise KeyError(model_key)
        return self._models[model_key]

    def build(self, model_key: str) -> BaseSktimeModel:
        return self.get(model_key).model_cls()

    def get_schema(self, model_key: str) -> dict:
        entry = self.get(model_key)
        return entry.model_cls.get_param_schema()


sktime_registry = SktimeRegistry()


def register_sktime_model(model_cls: type[BaseSktimeModel]) -> type[BaseSktimeModel]:
    return sktime_registry.register(model_cls)
