"""
工作流日志 ORM 模型
====================

对应统一 DB 中的表：
  - quant_workflow_log — 工作流执行日志
"""

import uuid
from datetime import datetime

from sqlalchemy import Column, ForeignKey, String, Text

from backend.src.db.engine import Base


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class WorkflowLogORM(Base):
    """工作流执行日志表

    记录工作流执行过程中每个节点的日志信息，
    与 WorkflowRunORM 关联，支持按 run_id 和 level 过滤查询。
    """

    __tablename__ = "quant_workflow_log"

    id = Column(String, primary_key=True, default=lambda: uuid.uuid4().hex)
    run_id = Column(
        String,
        ForeignKey("quant_workflow_run.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    node_id = Column(String, nullable=True)
    node_type = Column(String(50), nullable=True)
    level = Column(String(10), nullable=False, default="INFO")  # DEBUG / INFO / WARNING / ERROR
    message = Column(Text, nullable=False)
    timestamp = Column(String(30), nullable=False, default=_now_str)

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "id": self.id,
            "run_id": self.run_id,
            "node_id": self.node_id,
            "node_type": self.node_type,
            "level": self.level,
            "message": self.message,
            "timestamp": self.timestamp,
        }
