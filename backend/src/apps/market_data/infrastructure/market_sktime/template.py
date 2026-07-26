"""
market_sktime/template.py - 模板与场景管理服务
===========================================
提供参数模板、脉冲场景的保存与查询功能。
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime
from typing import Any

from backend.src.apps.market_data.infrastructure.market_sktime.registry import store
from backend.src.apps.market_data.infrastructure.sktime_integration.parser import ParamSchemaParser
from backend.src.apps.market_data.infrastructure.sktime_integration.registry import sktime_registry

logger = logging.getLogger(__name__)


class SktimeTemplateService:
    """模板与场景管理服务"""

    def __init__(self, repository=None) -> None:
        self.repository = repository
        self.param_parser = ParamSchemaParser()

    def list_templates(self, request_context: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        """列出模板"""
        if not request_context:
            return store.list_templates()
        user_id = request_context["user_id"]
        tenant_id = request_context.get("tenant_id")
        return [
            item
            for item in store.list_templates()
            if item.get("visibility") == "public"
            or item.get("user_id") == user_id
            or (item.get("visibility") == "team" and item.get("tenant_id") == tenant_id)
        ]

    def list_impulse_scenarios(self, request_context: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        """列出脉冲场景"""
        if not request_context:
            return store.list_impulse_scenarios()
        user_id = request_context["user_id"]
        tenant_id = request_context.get("tenant_id")
        return [
            item
            for item in store.list_impulse_scenarios()
            if item.get("visibility") == "public"
            or item.get("user_id") == user_id
            or (item.get("visibility") == "team" and item.get("tenant_id") == tenant_id)
        ]

    def save_impulse_scenario(
        self,
        name: str,
        model_key: str,
        visibility: str,
        params: dict[str, Any],
        request_context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """保存脉冲场景"""
        scenario_id = str(uuid.uuid4())
        payload = {
            "id": scenario_id,
            "name": name,
            "model_key": model_key,
            "visibility": visibility,
            "params": params,
            "user_id": request_context["user_id"] if request_context else None,
            "tenant_id": request_context.get("tenant_id") if request_context else None,
            "created_at": datetime.utcnow().isoformat(),
        }
        store.put_impulse_scenario(scenario_id, payload)
        if self.repository:
            self.repository.upsert("market_sktime_impulse_scenarios", payload)
        return payload

    def save_template(
        self,
        name: str,
        model_key: str,
        params: dict[str, Any],
        request_context: dict[str, Any] | None = None,
        visibility: str = "private",
    ) -> dict[str, Any]:
        """保存参数模板"""
        payload_params = dict(params or {})
        execution_settings = payload_params.get("execution_settings")
        if not isinstance(execution_settings, dict):
            schema = sktime_registry.get_schema(model_key)
            payload_params = self.param_parser.parse(schema, payload_params)
        template_id = str(uuid.uuid4())
        payload = {
            "id": template_id,
            "name": name,
            "model_key": model_key,
            "params": payload_params,
            "visibility": visibility,
            "user_id": request_context["user_id"] if request_context else None,
            "tenant_id": request_context.get("tenant_id") if request_context else None,
            "created_at": datetime.utcnow().isoformat(),
        }
        store.put_template(template_id, payload)
        if self.repository:
            self.repository.upsert("market_sktime_param_templates", payload)
        return payload
