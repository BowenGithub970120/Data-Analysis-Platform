"""
Market Insight 操作审计日志 ORM Model
========================================
记录所有配置变更操作，满足量化金融产品的审计追溯需求。

每一条日志记录：
  - 操作人（user_id）
  - 操作类型（action: save_config / delete_version / upload_excel / ...）
  - 变更详情（old_value / new_value）
  - 操作时间（created_at）
  - 操作结果（success / error）
"""

from sqlalchemy import Column, Index, Integer, String, Text

from backend.src.db.base import Base


class MarketInsightAuditLog(Base):
    """Insight 操作审计日志"""

    __tablename__ = "market_insight_audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(80), nullable=False, index=True)
    action = Column(String(40), nullable=False, index=True)
    resource_type = Column(String(40), default="")
    resource_id = Column(String(80), default="")
    old_value = Column(Text, default="")
    new_value = Column(Text, default="")
    result = Column(String(20), default="success")  # success / error
    error_message = Column(Text, default="")
    ip_address = Column(String(45), default="")
    created_at = Column(String(30), nullable=False)

    __table_args__ = (
        Index("idx_mi_audit_user_time", "user_id", "created_at"),
        Index("idx_mi_audit_action_time", "action", "created_at"),
    )
