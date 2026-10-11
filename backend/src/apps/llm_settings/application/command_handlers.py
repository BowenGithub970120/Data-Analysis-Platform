"""LLM 大模型配置 - 命令处理器（写操作）

API 层通过 CommandHandler 执行写操作，不直接接触 Infrastructure。
依赖方向：application → domain → infrastructure
"""

from __future__ import annotations

import logging

import httpx

from backend.src.shared.common import DECRYPT_FAILED_MSG as _DECRYPT_FAILED_MSG
from backend.src.shared.common import decrypt_api_key, encrypt_api_key

from ..domain.entities import Prompt, Provider
from ..domain.repositories import LLMUsageRepository, PromptRepository, ProviderRepository
from .commands import (
    CreatePromptCommand,
    CreateProviderCommand,
    DeletePromptCommand,
    DeleteProviderCommand,
    LogUsageCommand,
    TestConnectionCommand,
    UpdatePromptCommand,
    UpdateProviderCommand,
)

logger = logging.getLogger(__name__)

_SENTINEL_KEEP = "__KEEP__"


# ── Provider 命令处理器 ──────────────────────────────


class ProviderCommandHandler:
    """Provider 命令处理器

    负责所有 Provider 相关的写操作：创建、更新、删除、测试连接。
    """

    def __init__(self, provider_repo: ProviderRepository):
        self._repo = provider_repo

    def handle_create(self, cmd: CreateProviderCommand) -> Provider:
        """处理创建 Provider"""
        # 检查 slug 唯一性
        existing = self._repo.get_by_slug(cmd.slug)
        if existing:
            raise ValueError(f"Provider slug '{cmd.slug}' 已存在")

        encrypted = encrypt_api_key(cmd.api_key) if cmd.api_key else ""

        provider = Provider(
            name=cmd.name,
            slug=cmd.slug,
            provider_type=cmd.provider_type,
            base_url=cmd.base_url,
            api_key_encrypted=encrypted,
            default_model=cmd.default_model,
            extra_headers=cmd.extra_headers,
            is_enabled=cmd.is_enabled,
            sort_order=cmd.sort_order,
        )
        return self._repo.create(provider)

    def handle_update(self, cmd: UpdateProviderCommand) -> Provider | None:
        """处理更新 Provider

        返回更新后的 Provider，若不存在返回 None。
        api_key 特殊值：
          - "__KEEP__" : 保持原有密钥
          - ""         : 清空密钥
          - 其他值      : 替换为新密钥
        """
        existing = self._repo.get_by_id(cmd.provider_id)
        if not existing:
            return None

        # 检查 slug 唯一性（如果 slug 变了）
        if cmd.slug != existing.slug:
            dup = self._repo.get_by_slug(cmd.slug)
            if dup:
                raise ValueError(f"Provider slug '{cmd.slug}' 已存在")

        # 处理 API Key
        new_api_key_encrypted: str | None = None
        if cmd.api_key == _SENTINEL_KEEP:
            # 保持原值 — 不设置 api_key_encrypted（None 表示不修改）
            pass
        elif cmd.api_key == "":
            new_api_key_encrypted = ""
        else:
            new_api_key_encrypted = encrypt_api_key(cmd.api_key)

        provider = Provider(
            name=cmd.name,
            slug=cmd.slug,
            provider_type=cmd.provider_type,
            base_url=cmd.base_url,
            api_key_encrypted=new_api_key_encrypted,
            default_model=cmd.default_model,
            extra_headers=cmd.extra_headers,
            is_enabled=cmd.is_enabled,
            sort_order=cmd.sort_order,
        )
        return self._repo.update_by_id(cmd.provider_id, provider)

    def handle_delete(self, cmd: DeleteProviderCommand) -> bool:
        """处理删除 Provider，返回是否成功删除"""
        return self._repo.delete_by_id(cmd.provider_id)

    async def handle_test_connection(self, cmd: TestConnectionCommand) -> tuple[bool, str, list[str]]:
        """处理测试连接

        返回 (success, message, models)
        """
        models: list[str] = []
        api_key = cmd.api_key

        # 若指定了 provider_id，从 DB 读取配置
        if not api_key and cmd.provider_id:
            provider = self._repo.get_by_id(cmd.provider_id)
            if provider and provider.api_key_encrypted:
                dek = decrypt_api_key(provider.api_key_encrypted)
                if dek and dek != _DECRYPT_FAILED_MSG:
                    api_key = dek

        if cmd.provider_type == "ollama":
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.get(f"{cmd.base_url}/api/tags")
                    resp.raise_for_status()
                    data = resp.json()
                    models = [m["name"] for m in data.get("models", [])]
                return True, "连接成功", models
            except Exception as e:
                return False, f"连接失败: {e}", []

        base_url = cmd.base_url.rstrip("/")

        if cmd.provider_type == "openai_compat":
            endpoint = f"{base_url}/models"
            headers = {"Authorization": f"Bearer {api_key}"}
        elif cmd.provider_type == "anthropic":
            endpoint = f"{base_url}/models"
            headers = {"x-api-key": api_key, "anthropic-version": "2023-06-01"}
        else:
            return False, f"不支持的协议类型: {cmd.provider_type}", []

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(endpoint, headers=headers)
                if resp.status_code == 404:
                    return (
                        False,
                        f"连接失败: HTTP 404，请求地址 {endpoint}（可能 Base URL 或模型路径不正确）",
                        [],
                    )
                resp.raise_for_status()
                data = resp.json()

            if cmd.provider_type in ("openai_compat", "anthropic"):
                models = [m["id"] for m in data.get("data", [])]

            return True, f"连接成功，检测到 {len(models)} 个模型", models[:50]
        except Exception as e:
            logger.warning(f"测试连接失败 (type={cmd.provider_type}, url={cmd.base_url}): {e}")
            return False, f"连接失败: {e}", []

    def handle_get_key(self, provider_id: str) -> str | None:
        """获取解密后的 API Key

        返回明文 key，若不存在或解密失败返回 None。
        调用方需自行处理权限校验（confirm 检查）。
        """
        provider = self._repo.get_by_id(provider_id)
        if not provider:
            return None

        plain = decrypt_api_key(provider.api_key_encrypted or "")
        if plain == _DECRYPT_FAILED_MSG:
            return None
        return plain


# ── Prompt 命令处理器 ────────────────────────────────


class PromptCommandHandler:
    """Prompt 模板命令处理器"""

    def __init__(self, prompt_repo: PromptRepository):
        self._repo = prompt_repo

    def handle_create(self, cmd: CreatePromptCommand) -> Prompt:
        """处理创建 Prompt 模板"""
        prompt = Prompt(
            name=cmd.name,
            category=cmd.category,
            content=cmd.content,
            sort_order=cmd.sort_order,
        )
        return self._repo.create(prompt)

    def handle_update(self, cmd: UpdatePromptCommand) -> Prompt | None:
        """处理更新 Prompt 模板

        内置模板不可修改，返回 False 表示拒绝。
        """
        existing = self._repo.get_by_id(cmd.prompt_id)
        if not existing:
            return None
        if existing.is_builtin:
            raise PermissionError("内置模板不可修改")

        prompt = Prompt(
            name=cmd.name,
            category=cmd.category,
            content=cmd.content,
        )
        return self._repo.update(cmd.prompt_id, prompt)

    def handle_delete(self, cmd: DeletePromptCommand) -> bool:
        """处理删除 Prompt 模板

        内置模板不可删除，返回 False 表示拒绝。
        """
        existing = self._repo.get_by_id(cmd.prompt_id)
        if not existing:
            return False
        if existing.is_builtin:
            raise PermissionError("内置模板不可删除")
        return self._repo.delete(cmd.prompt_id)

    def handle_seed_builtin(self) -> int:
        """注入内置 Prompt 模板（幂等）"""
        return self._repo.seed_builtin()


# ── Usage Log 命令处理器 ─────────────────────────────


class UsageLogCommandHandler:
    """LLM 使用日志命令处理器"""

    def __init__(self, usage_repo: LLMUsageRepository):
        self._repo = usage_repo

    def handle_log_usage(self, cmd: LogUsageCommand) -> None:
        """处理记录使用日志"""
        self._repo.log_usage(
            provider_slug=cmd.provider_slug,
            provider_name=cmd.provider_name,
            model=cmd.model,
            request_type=cmd.request_type,
            prompt_tokens=cmd.prompt_tokens,
            completion_tokens=cmd.completion_tokens,
            latency_ms=cmd.latency_ms,
            status=cmd.status,
            error_msg=cmd.error_msg,
        )
