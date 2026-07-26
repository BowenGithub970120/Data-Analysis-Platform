"""
market_sktime_catalog.py - 模型目录服务
=======================================
提供模型发现、目录查询、Schema 获取等功能。
"""

from __future__ import annotations

import logging
from typing import Any

from backend.src.apps.market_data.infrastructure.sktime_integration.parser import ParamSchemaParser
from backend.src.apps.market_data.infrastructure.sktime_integration.registry import sktime_registry

logger = logging.getLogger(__name__)


class SktimeCatalogService:
    """模型目录服务"""

    def __init__(self) -> None:
        self.param_parser = ParamSchemaParser()
        sktime_registry.autodiscover()

    def get_model_catalog(self) -> list[dict[str, Any]]:
        """获取所有可用模型的目录信息"""
        return [
            {
                "key": item.key,
                "label": item.label,
                "description": item.description,
                "category": item.category,
                "supports_auto_tune": item.supports_auto_tune,
                "supports_exogenous": item.supports_exogenous,
                "recommended_for": item.recommended_for,
                "quick_start_params": item.quick_start_params,
                "scenario_tags": getattr(item.model_cls, "scenario_tags", []),
                "preferred_sample_range": getattr(item.model_cls, "preferred_sample_range", {}),
            }
            for item in sktime_registry.list_models()
        ]

    def get_model_list(self) -> list[dict[str, Any]]:
        """别名：与 get_model_catalog 等价，兼容旧路由调用"""
        return self.get_model_catalog()

    def get_model_schema(self, model_key: str) -> dict[str, Any]:
        """获取指定模型的参数 Schema"""
        schema = sktime_registry.get_schema(model_key)
        return {
            "model_key": model_key,
            "schema": schema,
            "defaults": self.param_parser.build_defaults(schema),
        }

    def get_health_status(self) -> dict[str, Any]:
        """健康检查：返回模型注册表状态"""
        models = sktime_registry.list_models()
        return {
            "status": "ok",
            "model_count": len(models),
            "categories": list(set(m.category for m in models)),
        }
