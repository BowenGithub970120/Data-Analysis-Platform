"""Ollama API 请求/响应模型"""


from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    """单条对话消息"""

    role: str = Field(..., description="角色: user / assistant / system")
    content: str = Field(..., description="消息内容")


class ChatRequest(BaseModel):
    """聊天请求"""

    messages: list[ChatMessage] = Field(..., description="对话历史（含当前用户消息）")
    model: str = Field(default="deepseek-r1:8b", description="Ollama 模型名")
    temperature: float = Field(default=0.7, ge=0, le=2, description="采样温度")
    max_tokens: int = Field(default=4096, ge=1, le=32768, alias="maxTokens")
    stream: bool = Field(default=False, description="是否流式返回")
    enable_search: bool = Field(default=False, alias="enableSearch", description="是否开启网络搜索")
    think: bool | None = Field(default=None, description="推理模型思考开关(None=模型默认, True=开启, False=跳过)")

    model_config = {"populate_by_name": True}


class ChatResponse(BaseModel):
    """非流式聊天响应"""

    content: str = Field(..., description="AI 回复内容")
    model: str = Field(default="", description="使用的模型名")
    prompt_tokens: int = Field(default=0, alias="promptTokens")
    completion_tokens: int = Field(default=0, alias="completionTokens")

    model_config = {"populate_by_name": True}


class ModelInfo(BaseModel):
    """Ollama 模型信息"""

    name: str = Field(..., description="模型名（如 deepseek-r1:8b）")
    size: int = Field(default=0, description="模型大小（字节）")
    modified_at: str = Field(default="", alias="modifiedAt", description="最后修改时间")

    model_config = {"populate_by_name": True}


class ModelsResponse(BaseModel):
    """模型列表响应"""

    models: list[ModelInfo]
    active_model: str = Field(default="", alias="activeModel")

    model_config = {"populate_by_name": True}


class ModelActionRequest(BaseModel):
    """模型内存管理请求（预加载/卸载）"""

    model: str = Field(..., description="Ollama 模型名")
