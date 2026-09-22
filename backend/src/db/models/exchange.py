"""
交易所账户 ORM 模型
====================

对应统一 DB 中的表：
  - quant_exchange_account — 交易所 API 密钥（加密存储）
"""

import uuid
from datetime import datetime

from sqlalchemy import Column, Integer, LargeBinary, String, Text

from backend.src.db.engine import Base


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class ExchangeAccountORM(Base):
    """交易所账户表（API 密钥加密存储）"""

    __tablename__ = "quant_exchange_account"

    id = Column(String, primary_key=True, default=lambda: uuid.uuid4().hex)
    user_id = Column(String, nullable=False, index=True)
    exchange_id = Column(String(20), nullable=False, index=True)
    label = Column(String(50), nullable=True)
    api_key_encrypted = Column(LargeBinary, nullable=False)
    secret_encrypted = Column(LargeBinary, nullable=False)
    passphrase_encrypted = Column(LargeBinary, nullable=True)
    is_testnet = Column(Integer, nullable=False, default=0)
    config_json = Column(Text, nullable=False, default="{}")
    created_at = Column(String(30), nullable=False, default=_now_str)
    updated_at = Column(String(30), nullable=False, default=_now_str)

    def to_dict(self, mask_secrets: bool = True) -> dict:
        result = {
            "id": self.id,
            "user_id": self.user_id,
            "exchange_id": self.exchange_id,
            "label": self.label,
            "is_testnet": self.is_testnet,
            "config_json": self.config_json,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
        if not mask_secrets:
            result["api_key_encrypted"] = self.api_key_encrypted
            result["secret_encrypted"] = self.secret_encrypted
            result["passphrase_encrypted"] = self.passphrase_encrypted
        return result
