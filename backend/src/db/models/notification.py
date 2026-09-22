"""
通知 ORM 模型
==============

对应统一 DB 中的表：
  - quant_notification_config    — 通知渠道配置
  - quant_strategy_notification  — 策略-通知绑定
  - quant_signal_log             — 信号日志
"""

import uuid
from datetime import datetime

from sqlalchemy import Column, ForeignKey, String, Text

from backend.src.db.engine import Base


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class NotificationConfigORM(Base):
    """通知渠道配置表"""

    __tablename__ = "quant_notification_config"

    id = Column(String, primary_key=True, default=lambda: uuid.uuid4().hex)
    user_id = Column(String, nullable=False, index=True)
    name = Column(String(50), nullable=False)
    channels_json = Column(Text, nullable=False, default="{}")
    targets_json = Column(Text, nullable=False, default="{}")
    created_at = Column(String(30), nullable=False, default=_now_str)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "name": self.name,
            "channels_json": self.channels_json,
            "targets_json": self.targets_json,
            "created_at": self.created_at,
        }


class StrategyNotificationORM(Base):
    """策略-通知绑定表"""

    __tablename__ = "quant_strategy_notification"

    id = Column(String, primary_key=True, default=lambda: uuid.uuid4().hex)
    strategy_id = Column(String, nullable=False, index=True)
    notification_config_id = Column(
        String, ForeignKey("quant_notification_config.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_at = Column(String(30), nullable=False, default=_now_str)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "strategy_id": self.strategy_id,
            "notification_config_id": self.notification_config_id,
            "created_at": self.created_at,
        }


class SignalLogORM(Base):
    """信号日志表"""

    __tablename__ = "quant_signal_log"

    id = Column(String, primary_key=True, default=lambda: uuid.uuid4().hex)
    user_id = Column(String, nullable=False, index=True)
    strategy_id = Column(String, nullable=False, index=True)
    strategy_name = Column(String(100), nullable=True)
    signal_type = Column(String(20), nullable=False)
    symbol = Column(String(30), nullable=False)
    direction = Column(String(10), nullable=True)
    exchange_id = Column(String(20), nullable=True)
    order_result_json = Column(Text, nullable=True)
    notified_channels_json = Column(Text, nullable=True)
    created_at = Column(String(30), nullable=False, default=_now_str)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "strategy_id": self.strategy_id,
            "strategy_name": self.strategy_name,
            "signal_type": self.signal_type,
            "symbol": self.symbol,
            "direction": self.direction,
            "exchange_id": self.exchange_id,
            "order_result_json": self.order_result_json,
            "notified_channels_json": self.notified_channels_json,
            "created_at": self.created_at,
        }
