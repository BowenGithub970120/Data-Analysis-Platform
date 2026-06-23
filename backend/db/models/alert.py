"""
量化告警 ORM Models
===================
对应原表 quant_alert_rules + quant_alert_events + quant_alert_channel_settings
（database/data/quant_alerts.db → unified.db）
"""

from sqlalchemy import (
    CheckConstraint,
    Column,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from backend.db.engine import Base


class AlertRule(Base):
    __tablename__ = "quant_alert_rules"

    id = Column(String, primary_key=True)
    user_id = Column(String, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    rule_type = Column(String(30), nullable=False)
    condition = Column(Text, nullable=False)
    is_active = Column(Integer, default=1)
    trigger_count = Column(Integer, default=0)
    last_triggered = Column(String(30))
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30), nullable=False)

    # 关系
    events = relationship(
        "AlertEvent",
        back_populates="rule",
        cascade="all, delete-orphan",
        order_by="AlertEvent.created_at.desc()",
    )


class AlertEvent(Base):
    __tablename__ = "quant_alert_events"

    id = Column(String, primary_key=True)
    rule_id = Column(String, ForeignKey("quant_alert_rules.id", ondelete="CASCADE"), nullable=False)
    severity = Column(String(20), default="info")
    message = Column(Text, default="")
    payload = Column(Text, default="{}")
    created_at = Column(String(30), nullable=False)
    read_at = Column(String(30))
    resolved_at = Column(String(30))

    # 关系
    rule = relationship("AlertRule", back_populates="events")

    __table_args__ = (Index("idx_quant_alert_events_rule_created", "rule_id", "created_at"),)


class AlertChannelSettings(Base):
    __tablename__ = "quant_alert_channel_settings"

    id = Column(Integer, primary_key=True)
    smtp_host = Column(String(200), default="smtp.qq.com")
    smtp_port = Column(Integer, default=587)
    smtp_user = Column(String(200), default="")
    smtp_pass = Column(Text, default="")
    smtp_from = Column(String(200), default="")
    wechat_webhook = Column(Text, default="")
    sms_api_url = Column(Text, default="")
    updated_at = Column(String(30), nullable=False)

    __table_args__ = (CheckConstraint("id = 1", name="ck_channel_settings_singleton"),)
