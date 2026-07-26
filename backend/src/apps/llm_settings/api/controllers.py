"""大模型 Provider 配置 API — 聚合入口

路由已按功能拆分为子模块：
  - provider_routes: Provider CRUD + 测试连接 + Key 查看
  - usage_prompt_routes: 消耗统计 + Prompt 模板 + 日志 + 模型价格
  - chat_routes: 统一聊天（流式 + 非流式）

router_registry 通过 import 此模块自动发现所有 APIRouter 实例。
"""

# 子路由 import（router_registry 自动发现所有 APIRouter 实例）
from .provider_routes import router as provider_router  # noqa: F401
from .usage_prompt_routes import router as usage_prompt_router  # noqa: F401
from .chat_routes import router as chat_router  # noqa: F401

# 向后兼容：导出共享工具
from ._shared import _SENTINEL_KEEP, _api_url, _mask_key  # noqa: F401

# 向后兼容：导出所有符号
from .provider_routes import (  # noqa: F401
    _orm_to_response,
    create_provider,
    delete_provider,
    get_provider_key,
    list_provider_types,
    list_providers,
    test_connection,
    update_provider,
)
from .usage_prompt_routes import (  # noqa: F401
    _seed_builtin_prompts,
    create_prompt,
    delete_prompt,
    list_all_unified_models,
    list_model_prices,
    list_prompts,
    update_prompt,
    usage_by_model,
    usage_by_provider,
    usage_logs,
    usage_summary,
)
from .chat_routes import UnifiedChatRequest, unified_chat, unified_chat_stream  # noqa: F401
