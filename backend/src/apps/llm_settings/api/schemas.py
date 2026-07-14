"""大模型 Provider 配置 API Schema"""


from pydantic import BaseModel, Field


class LLMProviderCreate(BaseModel):
    """创建 Provider"""

    name: str = Field(..., min_length=1, max_length=100, description="显示名称（如'火山引擎'）")
    slug: str = Field(
        ...,
        min_length=1,
        max_length=50,
        pattern=r"^[a-z0-9_-]+$",
        description="唯一标识（允许字母、数字、下划线、连字符）",
    )
    provider_type: str = Field(..., description="协议类型: ollama | openai_compat | anthropic")
    base_url: str = Field(..., min_length=1, max_length=500, description="API Base URL")
    api_key: str = Field(default="", max_length=500, description="API Key（明文，后端加密存储）")
    default_model: str = Field(default="", max_length=100, description="默认模型名")
    extra_headers: str = Field(default="{}", description="额外 HTTP Headers (JSON)")
    is_enabled: bool = Field(default=True)
    sort_order: int = Field(default=0, ge=0)


class LLMProviderUpdate(BaseModel):
    """更新 Provider（全量替换）"""

    name: str = Field(..., min_length=1, max_length=100)
    slug: str = Field(..., min_length=1, max_length=50, pattern=r"^[a-z0-9_-]+$")
    provider_type: str = Field(...)
    base_url: str = Field(..., min_length=1, max_length=500)
    api_key: str = Field(
        default="", max_length=500, description="传明文值则更新，传空字符串则保持原值，传 '__KEEP__' 保持原值"
    )
    default_model: str = Field(default="", max_length=100)
    extra_headers: str = Field(default="{}")
    is_enabled: bool = Field(default=True)
    sort_order: int = Field(default=0, ge=0)


class LLMProviderResponse(BaseModel):
    """返回给前端的 Provider 配置（API Key 脱敏）"""

    id: str
    name: str
    slug: str
    provider_type: str = Field(..., alias="providerType")
    base_url: str = Field(..., alias="baseUrl")
    api_key_masked: str = Field(default="", alias="apiKeyMasked", description="脱敏 Key 如 'sk-****abcd'")
    api_key_needs_reset: bool = Field(
        default=False, alias="apiKeyNeedsReset", description="加密密钥更换后需重新输入 API Key"
    )
    default_model: str = Field(default="", alias="defaultModel")
    extra_headers: str = Field(default="{}", alias="extraHeaders")
    is_enabled: bool = Field(default=True, alias="isEnabled")
    sort_order: int = Field(default=0, alias="sortOrder")
    created_at: str = Field(default="", alias="createdAt")
    updated_at: str = Field(default="", alias="updatedAt")

    model_config = {"populate_by_name": True}


class LLMProviderListResponse(BaseModel):
    providers: list[LLMProviderResponse]


class TestConnectionRequest(BaseModel):
    """测试 Provider 连接"""

    provider_type: str = Field(..., alias="providerType")
    base_url: str = Field(..., alias="baseUrl")
    api_key: str = Field(default="", alias="apiKey", description="明文 Key 用于临时测试")
    provider_id: str | None = Field(
        default=None, alias="providerId", description="Provider ID，apiKey 为空时从 DB 解密获取 Key 作为 fallback"
    )

    model_config = {"populate_by_name": True}


class TestConnectionResponse(BaseModel):
    success: bool
    message: str = Field(default="")
    models: list[str] = Field(default_factory=list, description="拉取到的模型列表")


class ProviderTypeInfo(BaseModel):
    """可用 Provider 类型信息"""

    type: str
    label: str
    description: str
    default_base_url: str = Field(default="", alias="defaultBaseUrl")
    headers_hint: str = Field(default="", alias="headersHint")

    model_config = {"populate_by_name": True}


BUILTIN_PROVIDER_TYPES: list[ProviderTypeInfo] = [
    ProviderTypeInfo(
        type="ollama",
        label="Ollama（本地）",
        description="本地部署的 Ollama 模型，默认端口 11434",
        default_base_url="http://127.0.0.1:11434",
        headers_hint="无需额外 Headers",
    ),
    ProviderTypeInfo(
        type="openai_compat",
        label="OpenAI 兼容",
        description="兼容 OpenAI /v1/chat/completions 的厂商（DeepSeek、通义千问、硅基流动、火山引擎等）",
        default_base_url="https://api.openai.com/v1",
        headers_hint='{"Authorization": "Bearer {api_key}"}',
    ),
    ProviderTypeInfo(
        type="anthropic",
        label="Anthropic",
        description="Claude 系列模型，Messages API (/v1/messages)",
        default_base_url="https://api.anthropic.com",
        headers_hint='{"x-api-key": "{api_key}", "anthropic-version": "2023-06-01"}',
    ),
]


class PromptCreate(BaseModel):
    """创建 Prompt 模板"""

    name: str = Field(..., min_length=1, max_length=100)
    category: str = Field(default="通用", max_length=50)
    content: str = Field(..., min_length=1)


class PromptUpdate(BaseModel):
    """更新 Prompt 模板"""

    name: str = Field(default="", max_length=100)
    category: str = Field(default="", max_length=50)
    content: str = Field(default="")
