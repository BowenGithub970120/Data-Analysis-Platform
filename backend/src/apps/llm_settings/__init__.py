"""大模型 Provider 配置管理（DDD 四层架构）

layers:
  api/            — FastAPI 路由 + Pydantic schema
  application/    — 命令/查询处理器（业务用例编排）
  domain/         — 领域实体 + 仓储接口
  infrastructure/ — SQLAlchemy 仓储实现
"""

from .api.controllers import router
from .domain import (
    BUILTIN_PROVIDER_TYPES,
    LLMUsageRepository,
    Prompt,
    PromptRepository,
    Provider,
    ProviderRepository,
    ProviderType,
)
from .infrastructure.repositories import (
    SQLLLMUsageRepository,
    SQLPromptRepository,
    SQLProviderRepository,
)

__all__ = [
    "router",
    "Provider",
    "Prompt",
    "ProviderType",
    "BUILTIN_PROVIDER_TYPES",
    "ProviderRepository",
    "PromptRepository",
    "LLMUsageRepository",
    "SQLProviderRepository",
    "SQLPromptRepository",
    "SQLLLMUsageRepository",
]
