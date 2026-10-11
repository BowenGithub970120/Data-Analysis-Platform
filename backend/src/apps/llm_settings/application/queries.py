"""LLM 大模型配置 - 查询对象（读操作）

所有读操作通过 Query 表达，由 QueryHandler 执行。
API 层只负责构造 Query 并调用 Handler，不直接接触 DB 或 Infrastructure。
"""

from __future__ import annotations

from dataclasses import dataclass

# ── Provider 查询 ────────────────────────────────────


@dataclass
class ListProvidersQuery:
    """查询所有 Provider 列表"""

    enabled_only: bool = False


@dataclass
class GetProviderQuery:
    """按 ID 查询单个 Provider"""

    provider_id: str


@dataclass
class GetProviderKeyQuery:
    """查询 Provider 解密后的 API Key"""

    provider_id: str
    confirm: bool = False


@dataclass
class ListProviderTypesQuery:
    """查询可用的 Provider 类型列表（静态数据）"""

    pass


# ── Prompt 查询 ──────────────────────────────────────


@dataclass
class ListPromptsQuery:
    """查询所有 Prompt 模板"""

    pass


# ── Usage 查询 ───────────────────────────────────────


@dataclass
class UsageSummaryQuery:
    """查询今日消耗概览"""

    pass


@dataclass
class UsageByProviderQuery:
    """按 Provider 统计使用量（近 7 天）"""

    days: int = 7


@dataclass
class UsageByModelQuery:
    """按模型统计使用量（近 7 天）"""

    days: int = 7


@dataclass
class UsageLogsQuery:
    """分页查询使用日志"""

    page: int = 1
    page_size: int = 20
    provider: str = ""
    model: str = ""


@dataclass
class ListModelPricesQuery:
    """查询模型价格配置"""

    pass


@dataclass
class ListAllUnifiedModelsQuery:
    """查询所有启用 Provider 的可用模型列表"""

    pass
