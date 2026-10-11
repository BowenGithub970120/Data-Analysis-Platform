"""LLM 大模型配置 - 查询处理器（读操作）

API 层通过 QueryHandler 执行读操作，不直接接触 Infrastructure。
依赖方向：application → domain → infrastructure
"""

from __future__ import annotations

import logging

import httpx

from backend.src.shared.common import DECRYPT_FAILED_MSG as _DECRYPT_FAILED_MSG
from backend.src.shared.common import decrypt_api_key

from ..domain.entities import Provider, ProviderType
from ..domain.repositories import LLMUsageRepository, PromptRepository, ProviderRepository
from .queries import (
    GetProviderKeyQuery,
    GetProviderQuery,
    ListAllUnifiedModelsQuery,
    ListModelPricesQuery,
    ListPromptsQuery,
    ListProvidersQuery,
    ListProviderTypesQuery,
    UsageByModelQuery,
    UsageByProviderQuery,
    UsageLogsQuery,
    UsageSummaryQuery,
)

logger = logging.getLogger(__name__)


# ── Provider 查询处理器 ──────────────────────────────


class ProviderQueryHandler:
    """Provider 查询处理器"""

    def __init__(self, provider_repo: ProviderRepository):
        self._repo = provider_repo

    def handle_list(self, query: ListProvidersQuery) -> list[Provider]:
        """处理查询 Provider 列表"""
        return self._repo.list_all(enabled_only=query.enabled_only)

    def handle_get(self, query: GetProviderQuery) -> Provider | None:
        """处理查询单个 Provider"""
        return self._repo.get_by_id(query.provider_id)

    def handle_get_key(self, query: GetProviderKeyQuery) -> str | None:
        """处理查询 Provider 解密后的 API Key

        调用方需自行确保 confirm=True 的权限校验已通过。
        """
        if not query.confirm:
            return None
        provider = self._repo.get_by_id(query.provider_id)
        if not provider:
            return None
        plain = decrypt_api_key(provider.api_key_encrypted or "")
        if plain == _DECRYPT_FAILED_MSG:
            return None
        return plain

    def handle_list_types(self, query: ListProviderTypesQuery) -> list[ProviderType]:
        """处理查询可用的 Provider 类型列表"""
        from ..domain.entities import BUILTIN_PROVIDER_TYPES

        return BUILTIN_PROVIDER_TYPES


# ── Prompt 查询处理器 ────────────────────────────────


class PromptQueryHandler:
    """Prompt 模板查询处理器"""

    def __init__(self, prompt_repo: PromptRepository):
        self._repo = prompt_repo

    def handle_list(self, query: ListPromptsQuery) -> list:
        """处理查询所有 Prompt 模板

        返回字典列表，与原 API 响应格式一致。
        """
        prompts = self._repo.list_all()
        return [
            {
                "id": p.id,
                "name": p.name,
                "category": p.category,
                "content": p.content,
                "isBuiltin": p.is_builtin,
                "sortOrder": p.sort_order,
                "createdAt": p.created_at,
                "updatedAt": p.updated_at,
            }
            for p in prompts
        ]


# ── Usage 查询处理器 ─────────────────────────────────


class UsageQueryHandler:
    """LLM 使用统计查询处理器"""

    def __init__(self, usage_repo: LLMUsageRepository):
        self._repo = usage_repo

    def handle_summary(self, query: UsageSummaryQuery) -> dict:
        """处理查询今日消耗概览"""
        return self._repo.get_summary_today()

    def handle_by_provider(self, query: UsageByProviderQuery) -> list[dict]:
        """处理按 Provider 统计使用量"""
        return self._repo.get_by_provider(days=query.days)

    def handle_by_model(self, query: UsageByModelQuery) -> list[dict]:
        """处理按模型统计使用量"""
        return self._repo.get_by_model(days=query.days)

    def handle_logs(self, query: UsageLogsQuery) -> tuple[int, list[dict]]:
        """处理分页查询使用日志"""
        return self._repo.get_logs(
            page=query.page,
            page_size=query.page_size,
            provider=query.provider,
            model=query.model,
        )

    def handle_list_prices(self, query: ListModelPricesQuery) -> dict:
        """处理查询模型价格配置"""
        from ..api.model_prices import DEFAULT_PRICE, MODEL_PRICES

        return {"prices": MODEL_PRICES, "defaultPrice": DEFAULT_PRICE}


# ── 统一模型列表查询处理器 ────────────────────────────


class UnifiedModelsQueryHandler:
    """所有 Provider 的可用模型列表查询处理器

    涉及跨 Provider 聚合 + 外部 API 调用，逻辑较复杂。
    """

    def __init__(self, provider_repo: ProviderRepository):
        self._provider_repo = provider_repo

    async def handle_list_all(self, query: ListAllUnifiedModelsQuery) -> dict:
        """处理查询所有启用 Provider 的可用模型列表"""
        from ..api._shared import _api_url

        providers = self._provider_repo.list_all(enabled_only=True)

        all_models: list[dict] = []

        for p in providers:
            models: list[str] = []
            api_key = decrypt_api_key(p.api_key_encrypted or "")
            if api_key == _DECRYPT_FAILED_MSG:
                logger.warning(f"Provider '{p.name}' API Key 解密失败，all-models 跳过")
                api_key = ""

            if p.provider_type == "ollama":
                try:
                    async with httpx.AsyncClient(timeout=10.0) as client:
                        resp = await client.get(f"{p.base_url}/api/tags")
                        resp.raise_for_status()
                        models = [m["name"] for m in resp.json().get("models", [])]
                except Exception:
                    pass
            elif p.provider_type in ("openai_compat", "anthropic"):
                if not api_key:
                    continue
                base = p.base_url.rstrip("/")
                headers = {"Authorization": f"Bearer {api_key}"}
                if p.provider_type == "anthropic":
                    headers = {"x-api-key": api_key, "anthropic-version": "2023-06-01"}
                try:
                    async with httpx.AsyncClient(timeout=10.0) as client:
                        resp = await client.get(_api_url(base, "models"), headers=headers)
                        if resp.status_code == 200:
                            models = [m["id"] for m in resp.json().get("data", [])]
                except Exception:
                    pass

            if models:
                all_models.append(
                    {
                        "providerName": p.name,
                        "providerSlug": p.slug,
                        "providerType": p.provider_type,
                        "models": models,
                        "defaultModel": p.default_model or (models[0] if models else ""),
                    }
                )

        flat = []
        for entry in all_models:
            for m in entry["models"]:
                flat.append(
                    {
                        "name": m,
                        "providerSlug": entry["providerSlug"],
                        "providerName": entry["providerName"],
                        "providerType": entry["providerType"],
                        "label": f"{entry['providerName']} — {m}",
                    }
                )

        return {"providers": all_models, "models": flat}
