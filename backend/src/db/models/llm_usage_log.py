"""LLM 使用日志 ORM Model"""

from sqlalchemy import Column, Integer, String, Text

from backend.src.db.engine import Base


class LLMUsageLog(Base):
    __tablename__ = "llm_usage_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    provider_slug = Column(String(50), nullable=False, index=True, comment="Provider 标识")
    provider_name = Column(String(100), nullable=False, comment="Provider 显示名")
    model = Column(String(100), nullable=False, comment="使用的模型名")
    request_type = Column(String(20), nullable=False, default="chat", comment="请求类型: chat/stream/rag/search")
    prompt_tokens = Column(Integer, default=0, comment="输入 token 数")
    completion_tokens = Column(Integer, default=0, comment="输出 token 数")
    latency_ms = Column(Integer, default=0, comment="响应耗时(毫秒)")
    status = Column(String(10), default="success", comment="success/error/aborted")
    error_msg = Column(Text, nullable=True, comment="错误信息")
    created_at = Column(String(30), nullable=False, index=True, comment="创建时间")

    def __repr__(self) -> str:
        return (
            f"<LLMUsageLog(id={self.id}, provider={self.provider_slug}, "
            f"model={self.model}, tokens_in={self.prompt_tokens}, tokens_out={self.completion_tokens})>"
        )
