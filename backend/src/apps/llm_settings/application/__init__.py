"""LLM 大模型配置 - 应用层（CQRS 命令/查询处理器）

依赖方向：api → application → domain → infrastructure
"""

from .command_handlers import (
    PromptCommandHandler,
    ProviderCommandHandler,
    UsageLogCommandHandler,
)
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
from .query_handlers import (
    PromptQueryHandler,
    ProviderQueryHandler,
    UnifiedModelsQueryHandler,
    UsageQueryHandler,
)

__all__ = [
    # Commands
    "CreateProviderCommand",
    "UpdateProviderCommand",
    "DeleteProviderCommand",
    "TestConnectionCommand",
    "CreatePromptCommand",
    "UpdatePromptCommand",
    "DeletePromptCommand",
    "LogUsageCommand",
    # Command Handlers
    "ProviderCommandHandler",
    "PromptCommandHandler",
    "UsageLogCommandHandler",
    # Queries
    "ListProvidersQuery",
    "GetProviderQuery",
    "GetProviderKeyQuery",
    "ListProviderTypesQuery",
    "ListPromptsQuery",
    "UsageSummaryQuery",
    "UsageByProviderQuery",
    "UsageByModelQuery",
    "UsageLogsQuery",
    "ListModelPricesQuery",
    "ListAllUnifiedModelsQuery",
    # Query Handlers
    "ProviderQueryHandler",
    "PromptQueryHandler",
    "UsageQueryHandler",
    "UnifiedModelsQueryHandler",
]
