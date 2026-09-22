"""
大模型 Provider 配置 ORM Model
=============================
存储用户配置的各 LLM Provider（火山引擎/DeepSeek/Anthropic 等）
"""

from sqlalchemy import Column, Integer, String, Text

from backend.src.db.engine import Base


class LLMProvider(Base):
    __tablename__ = "llm_providers"

    id = Column(String, primary_key=True)
    name = Column(String(100), nullable=False, comment="显示名称（如'火山引擎'）")
    slug = Column(String(50), unique=True, nullable=False, index=True, comment="唯一标识（如'volcano'）")
    provider_type = Column(String(30), nullable=False, comment="协议类型: ollama | openai_compat | anthropic")
    base_url = Column(String(500), nullable=False, comment="API Base URL")
    api_key_encrypted = Column(Text, nullable=True, comment="AES-256-GCM 加密的 API Key")
    default_model = Column(String(100), nullable=True, comment="默认模型名")
    extra_headers = Column(Text, nullable=True, comment="额外 HTTP Headers (JSON)")
    is_enabled = Column(Integer, default=1, comment="是否启用 1=启用 0=禁用")
    sort_order = Column(Integer, default=0, comment="排序权重")
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30), nullable=False)

    def __repr__(self) -> str:
        return f"<LLMProvider(id={self.id}, name={self.name}, type={self.provider_type})>"
