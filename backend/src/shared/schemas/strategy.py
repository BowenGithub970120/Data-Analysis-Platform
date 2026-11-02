"""
Strategy 业务域 - Model 层
================================

Pydantic 请求和响应模型定义。
"""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

# ── 请求模型 ─────────────────────────────────────────────


class StrategyCreateRequest(BaseModel):
    """创建策略请求"""

    name: str = Field(..., min_length=1, max_length=100, description="策略名称")
    description: str = Field("", max_length=500, description="策略描述")
    code: str = Field("", description="策略 Python 代码")
    params: dict = Field(default_factory=dict, description="策略参数")
    asset_class: str = Field("stock", description="资产类别: stock/future/option")
    tags: list[str] = Field(default_factory=list, description="标签列表")
    template_id: str | None = Field(None, description="来源模板 ID")

    @field_validator("asset_class")
    @classmethod
    def validate_asset_class(cls, v: str) -> str:
        allowed = {"stock", "future", "option"}
        if v not in allowed:
            raise ValueError(f"asset_class must be one of {allowed}, got '{v}'")
        return v


class StrategyUpdateRequest(BaseModel):
    """更新策略请求"""

    name: str | None = Field(None, min_length=1, max_length=100)
    description: str | None = None
    code: str | None = None
    params: dict | None = None
    asset_class: str | None = Field(None, description="资产类别: stock/future/option")
    status: str | None = Field(
        None,
        description=(
            "生命周期状态（后端状态机 9 态）。"
            "⚠️ 建议不要从保存路径传该字段 —— 状态推进由 /promote 端点裁决，"
            "直接写 status 会绕过状态机校验。"
        ),
    )
    tags: list[str] | None = None
    latest_evaluation: str | None = None
    score: float | None = None

    @field_validator("asset_class")
    @classmethod
    def validate_asset_class(cls, v: str | None) -> str | None:
        if v is None:
            return v
        allowed = {"stock", "future", "option"}
        if v not in allowed:
            raise ValueError(f"asset_class must be one of {allowed}, got '{v}'")
        return v

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str | None) -> str | None:
        """校验状态必须是后端状态机里的合法状态。

        ⚠️ 2026-11-02 新增。此前该字段无任何校验，前端写入的 ``ready``
        （后端状态机里根本不存在的词）被直接落库 → 该策略落在所有迁移表的
        允许来源之外 → ``/promote`` 永远 400，策略被永久锁死。

        历史遗留词（ready_for_backtest 等）在此归一到等价状态，不报错；
        真正未知的值则**拒绝**（422）—— 写入路径把未知值静默降级为 draft
        会篡改策略的真实生命周期（例如把实盘中的策略无声打回草稿）。
        """
        if v is None:
            return v
        from backend.src.apps.strategies.domain.entities import (
            LEGACY_STATUS_ALIASES as _LEGACY_STATUS_ALIASES,
        )
        from backend.src.apps.strategies.domain.entities import StrategyStatus

        parsed = StrategyStatus.parse_strict(v)
        if parsed is None:
            allowed = sorted({s.value for s in StrategyStatus} | set(_LEGACY_STATUS_ALIASES))
            raise ValueError(f"status must be one of {allowed}, got '{v}'")
        return parsed.value


class VersionSaveRequest(BaseModel):
    """保存版本请求"""

    version_name: str = Field(..., min_length=1, max_length=80, description="版本名称")
    code: str = Field(..., description="版本代码快照")
    params: dict = Field(default_factory=dict, description="版本参数")
    summary: str = Field("", max_length=300, description="本版本变更说明")
    set_as_default: bool = Field(False, description="是否设为默认版本")


class VersionRollbackRequest(BaseModel):
    """版本回滚请求"""

    version_id: str = Field(..., description="目标版本 UUID")


class VersionCompareRequest(BaseModel):
    """版本比较请求"""

    from_version_id: str = Field(..., description="源版本 ID")
    to_version_id: str = Field(..., description="目标版本 ID")


class StrategyPromoteRequest(BaseModel):
    """推进策略生命周期状态请求

    状态机（与 strategies/domain/entities.py::StrategyStatus 对齐）：
    draft → backtesting → pass → paper → live_ready → active ↔ paused → archived
    """

    target_status: str = Field(..., description="目标状态，如 paper / live_ready / active")


# ── 响应模型 ─────────────────────────────────────────────


class StrategyResponse(BaseModel):
    """策略响应"""

    id: str
    user_id: str
    name: str
    description: str
    code: str
    params: dict
    asset_class: str
    status: str
    tags: list[str]
    template_id: str | None
    latest_evaluation: str | None
    score: float | None
    created_at: str
    updated_at: str


class StrategyVersionResponse(BaseModel):
    """策略版本响应"""

    id: str
    strategy_id: str
    version_name: str
    code: str
    params: dict
    summary: str
    is_default: bool
    created_at: str


class VersionCompareResponse(BaseModel):
    """版本比较响应"""

    comparison_id: str
    from_version: dict
    to_version: dict
    code_diff: str
    params_diff: list[dict]
    changed_lines: int


class StrategyRegistryItem(BaseModel):
    """策略注册表项"""

    id: str
    name: str
    description: str | None = None
    category: str
    source: str
    params: list
