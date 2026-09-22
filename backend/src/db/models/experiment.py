"""
实验管道 ORM 模型
==================

对应统一 DB 中的表：
  - quant_experiment         — 实验记录
  - quant_experiment_result  — 实验结果（每变体一行）
"""

import uuid
from datetime import datetime

from sqlalchemy import Column, ForeignKey, Integer, String, Text

from backend.src.db.engine import Base


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class ExperimentORM(Base):
    """实验记录表"""

    __tablename__ = "quant_experiment"

    id = Column(String, primary_key=True, default=lambda: uuid.uuid4().hex)
    user_id = Column(String, nullable=False, index=True)
    strategy_id = Column(String, nullable=False, index=True)
    strategy_name = Column(String(100), nullable=False)
    config_json = Column(Text, nullable=False, default="{}")
    status = Column(String(20), nullable=False, default="pending", index=True)
    result_json = Column(Text, nullable=True)
    created_at = Column(String(30), nullable=False, default=_now_str)
    finished_at = Column(String(30), nullable=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "strategy_id": self.strategy_id,
            "strategy_name": self.strategy_name,
            "config_json": self.config_json,
            "status": self.status,
            "result_json": self.result_json,
            "created_at": self.created_at,
            "finished_at": self.finished_at,
        }


class ExperimentResultORM(Base):
    """实验结果表（每变体一行）"""

    __tablename__ = "quant_experiment_result"

    id = Column(String, primary_key=True, default=lambda: uuid.uuid4().hex)
    experiment_id = Column(String, ForeignKey("quant_experiment.id", ondelete="CASCADE"), nullable=False, index=True)
    variant_name = Column(String(100), nullable=False)
    overrides_json = Column(Text, nullable=False, default="{}")
    backtest_result_json = Column(Text, nullable=True)
    score_json = Column(Text, nullable=True)
    rank = Column(Integer, nullable=True)
    oos_score_json = Column(Text, nullable=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "experiment_id": self.experiment_id,
            "variant_name": self.variant_name,
            "overrides_json": self.overrides_json,
            "backtest_result_json": self.backtest_result_json,
            "score_json": self.score_json,
            "rank": self.rank,
            "oos_score_json": self.oos_score_json,
        }
