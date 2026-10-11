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
    def update_by_id(self, provider_id: str, provider: Provider) -> Provider | None:
        """更新已有 Provider（按 ID 匹配）"""
        ...

    @abstractmethod
    def delete(self, slug: str) -> bool:
        """删除 Provider（按 slug 匹配）"""
        ...

    @abstractmethod
    def delete_by_id(self, provider_id: str) -> bool:
        """删除 Provider（按 ID 匹配）"""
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
    def update(self, prompt_id: int, prompt: Prompt) -> Prompt | None:
        """更新已有 Prompt 模板（按 ID 匹配）"""
        ...

    @abstractmethod
    def delete(self, prompt_id: int) -> bool:
        """删除 Prompt 模板（按 ID 匹配）"""
        ...

    @abstractmethod
    def get_by_id(self, prompt_id: int) -> Prompt | None:
        """按 ID 获取 Prompt 模板"""
        ...

    @abstractmethod
    def list_all(self) -> list[Prompt]:
        """列出所有 Prompt 模板"""
        ...

    @abstractmethod
    def seed_builtin(self) -> int:
        """首次启动时注入内置 Prompt 模板，返回注入数量"""
        ...


class LLMUsageRepository(ABC):
    """LLM 用量统计仓储抽象"""

    @abstractmethod
    def log_usage(
        self,
        provider_slug: str,
        provider_name: str,
        model: str,
        request_type: str,
        prompt_tokens: int,
        completion_tokens: int,
        latency_ms: int,
        status: str = "success",
        error_msg: str = "",
    ) -> None:
        """记录一次 LLM 调用用量"""
        ...

    @abstractmethod
    def get_summary_today(self) -> dict:
        """获取今日消耗概览"""
        ...

    @abstractmethod
    def get_by_provider(self, days: int = 7) -> list[dict]:
        """按 Provider 统计使用量（近 N 天）"""
        ...

    @abstractmethod
    def get_by_model(self, days: int = 7) -> list[dict]:
        """按模型统计使用量（近 N 天）"""
        ...

    @abstractmethod
    def get_logs(
        self,
        page: int = 1,
        page_size: int = 20,
        provider: str = "",
        model: str = "",
    ) -> tuple[int, list[dict]]:
        """分页查询使用日志，返回 (total_count, logs)"""
        ...
