"""
回测对比 ORM Model
==================
对应表 quant_backtest_comparisons
"""

import json
from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    Index,
    String,
    Text,
)

from backend.src.db.engine import Base


class Comparison(Base):
    __tablename__ = "quant_backtest_comparisons"

    # 主键 & 基本信息
    id = Column(String, primary_key=True)
    user_id = Column(String, nullable=False, index=True)
    name = Column(String(200), nullable=False)
    description = Column(Text, default="")
    backtest_task_ids_json = Column(Text, default="[]")
    comparison_type = Column(String(20), nullable=False, default="metrics")  # metrics | full
    is_public = Column(Boolean, nullable=False, default=False)
    is_favorite = Column(Boolean, nullable=False, default=False)

    # 对比数据（4 维度，JSON 序列化）
    metrics_comparison_json = Column(Text, default="{}")
    equity_comparison_json = Column(Text, default="{}")
    trades_comparison_json = Column(Text, default="{}")
    drawdown_comparison_json = Column(Text, default="{}")

    # 时间戳
    created_at = Column(String(30), nullable=False, default=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    updated_at = Column(String(30), nullable=False, default=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    __table_args__ = (
        Index("idx_qbc_user_created", "user_id", "created_at"),
        Index("idx_qbc_user_favorite", "user_id", "is_favorite"),
    )

    # ── 便捷属性 ──────────────────────────────────────────────────────────────

    @property
    def backtest_task_ids(self) -> list[str]:
        try:
            return json.loads(self.backtest_task_ids_json) if self.backtest_task_ids_json else []
        except (json.JSONDecodeError, TypeError):
            return []

    @backtest_task_ids.setter
    def backtest_task_ids(self, value: list[str]):
        self.backtest_task_ids_json = json.dumps(value, ensure_ascii=False)

    @property
    def comparison_data(self) -> dict:
        return {
            "metrics_comparison": self._safe_json(self.metrics_comparison_json, {}),
            "equity_comparison": self._safe_json(self.equity_comparison_json, {}),
            "trades_comparison": self._safe_json(self.trades_comparison_json, {}),
            "drawdown_comparison": self._safe_json(self.drawdown_comparison_json, {}),
        }

    # ── 转换方法 ──────────────────────────────────────────────────────────────

    def to_dict(self) -> dict:
        """转换为前端兼容的字典（驼峰命名）。"""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "backtestTaskIds": self.backtest_task_ids,
            "comparisonType": self.comparison_type,
            "isPublic": self.is_public,
            "isFavorite": self.is_favorite,
            "userId": self.user_id,
            "comparisonData": self.comparison_data,
            "createdAt": self.created_at,
            "updatedAt": self.updated_at,
        }

    @staticmethod
    def _safe_json(val, default=None):
        try:
            return json.loads(val) if val else default
        except (json.JSONDecodeError, TypeError):
            return default
