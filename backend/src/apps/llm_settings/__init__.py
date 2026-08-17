"""大模型 Provider 配置管理。

api 直连 domain/infrastructure（无 application 命令/查询层），
故声明 api-only 架构模式（跳 CQRS、application 层可选）。
"""

__architecture_pattern__ = "api-only"

# router 已拆分为子模块，通过 controllers.py 聚合 export 发现
from .api.controllers import provider_router as router  # 向后兼容：provider_router 作为主路由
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
