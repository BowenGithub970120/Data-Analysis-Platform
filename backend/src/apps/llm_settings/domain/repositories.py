"""LLM 大模型配置 - 仓储接口（抽象基类）"""

from __future__ import annotations

from abc import ABC, abstractmethod

from ..domain.entities import Prompt, Provider


class ProviderRepository(ABC):
    """Provider 仓储抽象"""

    @abstractmethod
    def create(self, provider: Provider) -> Provider:
        """创建新 Provider"""
        ...

    @abstractmethod
    def update(self, slug: str, provider: Provider) -> Provider | None:
        """更新已有 Provider（按 slug 匹配）"""
        ...

    @abstractmethod
    def delete(self, slug: str) -> bool:
        """删除 Provider（按 slug 匹配）"""
        ...

    @abstractmethod
    def get_by_slug(self, slug: str) -> Provider | None:
        """按 slug 获取 Provider"""
        ...

    @abstractmethod
    def get_by_id(self, id: str) -> Provider | None:
        """按 ID 获取 Provider"""
        ...

    @abstractmethod
    def list_all(self, enabled_only: bool = False) -> list[Provider]:
        """列出所有 Provider"""
        ...


class PromptRepository(ABC):
    """Prompt 模板仓储抽象"""

    @abstractmethod
    def create(self, prompt: Prompt) -> Prompt:
        """创建新 Prompt 模板"""
        ...

    @abstractmethod
    def update(self, id: str, prompt: Prompt) -> Prompt | None:
        """更新已有 Prompt 模板"""
        ...

    @abstractmethod
    def delete(self, id: str) -> bool:
        """删除 Prompt 模板"""
        ...

    @abstractmethod
    def get_by_id(self, id: str) -> Prompt | None:
        """按 ID 获取 Prompt 模板"""
        ...

    @abstractmethod
    def list_all(self) -> list[Prompt]:
        """列出所有 Prompt 模板"""
        ...


class LLMUsageRepository(ABC):
    """LLM 用量统计仓储抽象"""

    @abstractmethod
    def log_usage(
        self,
        provider_slug: str,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        user_id: str | None = None,
    ) -> None:
        """记录一次 LLM 调用用量"""
        ...

    @abstractmethod
    def get_stats(
        self,
        days: int = 30,
        provider_slug: str | None = None,
    ) -> list[dict]:
        """获取用量统计数据"""
        ...
