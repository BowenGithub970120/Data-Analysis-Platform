"""Prompt 模板 ORM Model"""

from sqlalchemy import Column, Integer, String, Text

from backend.src.db.engine import Base


class PromptTemplate(Base):
    __tablename__ = "llm_prompt_templates"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, comment="模板名称（如'量化回测分析'）")
    category = Column(String(50), nullable=False, default="通用", comment="分类: 量化/代码/行情/通用")
    content = Column(Text, nullable=False, comment="System Prompt 内容")
    is_builtin = Column(Integer, default=0, comment="是否内置模板(1=不可删除)")
    sort_order = Column(Integer, default=0, comment="排序")
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30), nullable=False)

    def __repr__(self) -> str:
        return f"<PromptTemplate(id={self.id}, name={self.name})>"
