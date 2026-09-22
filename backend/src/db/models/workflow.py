"""
工作流 ORM 模型
================

对应统一 DB 中的表：
  - quant_workflow        — 工作流定义
  - quant_workflow_run    — 工作流运行记录
  - quant_workflow_node_output — 节点输出数据
"""

import uuid
from datetime import datetime

from sqlalchemy import Column, ForeignKey, Integer, String, Text

from backend.src.db.engine import Base


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class WorkflowORM(Base):
    """工作流定义表"""

    __tablename__ = "quant_workflow"

    id = Column(String, primary_key=True, default=lambda: uuid.uuid4().hex)
    user_id = Column(String, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    description = Column(String(500), nullable=True)
    graph_json = Column(Text, nullable=False, default="{}")
    version = Column(Integer, nullable=False, default=1)
    is_template = Column(Integer, nullable=False, default=0)  # 0=普通, 1=模板
    created_at = Column(String(30), nullable=False, default=_now_str)
    updated_at = Column(String(30), nullable=False, default=_now_str)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "name": self.name,
            "description": self.description,
            "graph_json": self.graph_json,
            "version": self.version,
            "is_template": self.is_template,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


class WorkflowRunORM(Base):
    """工作流运行记录表"""

    __tablename__ = "quant_workflow_run"

    id = Column(String, primary_key=True, default=lambda: uuid.uuid4().hex)
    workflow_id = Column(String, ForeignKey("quant_workflow.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String, nullable=False, index=True)
    status = Column(String(20), nullable=False, default="queued", index=True)
    started_at = Column(String(30), nullable=True)
    finished_at = Column(String(30), nullable=True)
    error_msg = Column(Text, nullable=True)
    parameters_snapshot = Column(Text, nullable=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "workflow_id": self.workflow_id,
            "user_id": self.user_id,
            "status": self.status,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "error_msg": self.error_msg,
            "parameters_snapshot": self.parameters_snapshot,
        }


class WorkflowNodeOutputORM(Base):
    """工作流节点输出数据表"""

    __tablename__ = "quant_workflow_node_output"

    id = Column(String, primary_key=True, default=lambda: uuid.uuid4().hex)
    run_id = Column(String, ForeignKey("quant_workflow_run.id", ondelete="CASCADE"), nullable=False, index=True)
    node_id = Column(String, nullable=False)
    output_json = Column(Text, nullable=True)
    output_type = Column(String(20), nullable=False, default="json")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "run_id": self.run_id,
            "node_id": self.node_id,
            "output_json": self.output_json,
            "output_type": self.output_type,
        }
