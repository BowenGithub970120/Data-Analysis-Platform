"""
Alert Pydantic Models
=====================
Request/Response schemas for Alert REST API.

层级：Model 层（Pydantic schemas）
"""

from __future__ import annotations

from pydantic import BaseModel, Field

# ── 告警规则 Schemas ────────────────────────────────────────────────────────


class AlertRuleCreate(BaseModel):
    """创建告警规则请求"""

    name: str = Field(..., description="规则名称")
    metric: str = Field(..., description="指标 key，如 max_drawdown")
    operator: str = Field(..., description="运算符: <, <=, >, >=, ==, !=")
    threshold: float = Field(..., description="触发阈值")
    frequency: str = Field("realtime", description="检查频率: realtime / daily / weekly")
    channels: list[str] = Field(default_factory=lambda: ["email"], description="通知渠道")
    channel_config: dict = Field(default_factory=dict, description="通知渠道配置")
    enabled: bool = Field(True, description="是否启用")
    description: str | None = Field(None, description="规则说明")


class AlertRuleUpdate(BaseModel):
    """更新告警规则请求"""

    name: str | None = None
    metric: str | None = None
    operator: str | None = None
    threshold: float | None = None
    frequency: str | None = None
    channels: list[str] | None = None
    channel_config: dict | None = None
    enabled: bool | None = None
    description: str | None = None


class AlertRuleResponse(BaseModel):
    """告警规则响应"""

    id: str
    name: str
    metric: str
    operator: str
    threshold: float
    frequency: str
    channels: list[str]
    channel_config: dict
    enabled: bool
    description: str
    trigger_count: int = 0
    last_triggered: str | None = None
    created_at: str
    updated_at: str


# ── 告警历史 Schemas ────────────────────────────────────────────────────────


class AlertEventCreate(BaseModel):
    """创建告警事件请求（内部使用）"""

    id: str | None = None
    rule_id: str = Field(..., description="关联规则 ID")
    severity: str = "info"
    message: str = ""
    payload: dict = Field(default_factory=dict)
    triggered_at: str | None = None
    read_at: str | None = None
    resolved_at: str | None = None


class AlertEventResponse(BaseModel):
    """告警事件响应"""

    id: str
    rule_id: str
    rule_name: str = ""
    metric: str = ""
    current_value: float = 0.0
    threshold: float = 0.0
    operator: str = ">"
    severity: str = "info"
    message: str
    channels: list[str] = Field(default_factory=list)
    triggered_at: str
    read_at: str | None = None
    resolved_at: str | None = None


class AlertHistoryResponse(BaseModel):
    """告警历史列表响应"""

    data: list[AlertEventResponse]
    total: int


# ── 通知渠道配置 Schemas ─────────────────────────────────────────────────────


class ChannelSettings(BaseModel):
    """通知渠道配置"""

    smtp_host: str = "smtp.qq.com"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_pass: str | None = None
    smtp_from: str = ""
    wechat_webhook: str = ""
    sms_api_url: str = ""
    smtp_pass_set: bool = False
    updated_at: str | None = None


class ChannelSettingsUpdate(BaseModel):
    """更新通知渠道配置请求"""

    smtp_host: str | None = None
    smtp_port: int | None = None
    smtp_user: str | None = None
    smtp_pass: str | None = None
    smtp_from: str | None = None
    wechat_webhook: str | None = None
    sms_api_url: str | None = None


# ── 测试相关 Schemas ─────────────────────────────────────────────────────────


class RuleTestPayload(BaseModel):
    """测试告警规则请求"""

    current_value: float = 0.0


class RuleTestResponse(BaseModel):
    """测试告警规则响应"""

    triggered: bool
    current_value: float
    message: str | None = None


class ChannelTestRequest(BaseModel):
    """测试通知渠道请求"""

    channel: str = "all"
    smtp_host: str = "smtp.qq.com"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_pass: str = ""
    wechat_webhook: str = ""
    sms_api_url: str = ""


class ChannelTestResult(BaseModel):
    """单个渠道测试结果"""

    channel: str
    ok: bool
    message: str


class ChannelTestResponse(BaseModel):
    """测试通知渠道响应"""

    channel: str
    results: list[ChannelTestResult]
