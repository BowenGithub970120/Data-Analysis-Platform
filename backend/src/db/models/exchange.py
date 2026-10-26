"""
交易所账户 / 实盘订单 / 风控规则 ORM 模型
=========================================

对应统一 DB 中的表：
  - quant_exchange_account — 交易所 API 密钥（加密存储）
  - quant_exchange_order   — 实盘下单记录（幂等 + 日交易计数 + 订单历史）
  - quant_risk_rule        — 风控规则（按 user_id 隔离持久化）

ADR-056（执行域资金安全基线）：quant_exchange_order 的 (account_id, biz_req_no)
唯一索引承担**下单幂等**（重复提交不重复下单）；quant_risk_rule 把原先只存在于
API 层进程内 dict 的风控规则落到 DB，并按 user_id 隔离。
"""

import json
import uuid
from datetime import datetime

from sqlalchemy import Column, Float, Index, Integer, LargeBinary, String, Text, UniqueConstraint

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
        return result

    def limits(self) -> dict:
        """解析账户级限额配置（ADR-056 决策 3：实盘限额必填，缺失即拒单）。"""
        try:
            data = json.loads(self.config_json or "{}")
        except (TypeError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}


class ExchangeOrderORM(Base):
    """实盘下单记录（幂等键 + 状态机 + 审计留痕）"""

    __tablename__ = "quant_exchange_order"
    __table_args__ = (
        UniqueConstraint("account_id", "biz_req_no", name="uq_quant_exchange_order_biz_req"),
        Index("ix_quant_exchange_order_user_created", "user_id", "created_at"),
    )

    id = Column(String, primary_key=True, default=lambda: uuid.uuid4().hex)
    biz_req_no = Column(String(64), nullable=False)
    user_id = Column(String, nullable=False, index=True)
    account_id = Column(String, nullable=False, index=True)
    exchange_id = Column(String(20), nullable=False)
    symbol = Column(String(40), nullable=False)
    side = Column(String(10), nullable=False)
    amount = Column(Float, nullable=False, default=0.0)
    market_type = Column(String(20), nullable=True)
    # pending / succeeded / failed / rejected
    status = Column(String(20), nullable=False, default="pending", index=True)
    reject_reason = Column(String(500), nullable=True)
    # 1 = 实盘（真实资金）；0 = 测试网
    is_live = Column(Integer, nullable=False, default=0)
    request_json = Column(Text, nullable=True)
    response_json = Column(Text, nullable=True)
    created_at = Column(String(30), nullable=False, default=_now_str)
    updated_at = Column(String(30), nullable=False, default=_now_str)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "biz_req_no": self.biz_req_no,
            "account_id": self.account_id,
            "exchange_id": self.exchange_id,
            "symbol": self.symbol,
            "side": self.side,
            "amount": self.amount,
            "market_type": self.market_type,
            "status": self.status,
            "reject_reason": self.reject_reason,
            "is_live": self.is_live,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


class RiskRuleORM(Base):
    """风控规则（按 user_id 隔离；ADR-056 决策 2）"""

    __tablename__ = "quant_risk_rule"
    __table_args__ = (
        UniqueConstraint("user_id", "rule_type", name="uq_quant_risk_rule_user_type"),
        Index("ix_quant_risk_rule_user_status", "user_id", "status"),
    )

    id = Column(String, primary_key=True, default=lambda: uuid.uuid4().hex)
    user_id = Column(String, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    rule_type = Column(String(40), nullable=False)
    description = Column(String(500), nullable=True)
    threshold_value = Column(Float, nullable=False, default=0.0)
    # warn / block / liquidate
    severity = Column(String(20), nullable=False, default="block")
    # active / paused / triggered / disabled
    status = Column(String(20), nullable=False, default="active")
    scope = Column(String(50), nullable=False, default="global")
    cooldown_seconds = Column(Integer, nullable=False, default=0)
    metadata_json = Column(Text, nullable=False, default="{}")
    # 1 = 系统默认规则（不可删除，只能改状态）
    is_default = Column(Integer, nullable=False, default=0)
    trigger_count = Column(Integer, nullable=False, default=0)
    last_triggered_at = Column(String(30), nullable=True)
    created_at = Column(String(30), nullable=False, default=_now_str)
    updated_at = Column(String(30), nullable=False, default=_now_str)

    def to_dict(self) -> dict:
        try:
            meta = json.loads(self.metadata_json or "{}")
        except (TypeError, ValueError):
            meta = {}
        return {
            "id": self.id,
            "name": self.name,
            "rule_type": self.rule_type,
            "description": self.description or "",
            "threshold_value": self.threshold_value,
            "severity": self.severity,
            "status": self.status,
            "scope": self.scope,
            "cooldown_seconds": self.cooldown_seconds,
            "metadata": meta if isinstance(meta, dict) else {},
            "is_default": self.is_default,
            "trigger_count": self.trigger_count,
            "last_triggered_at": self.last_triggered_at,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
