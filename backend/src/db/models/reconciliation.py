"""
Forecast Reconciliation ORM 模型
=================================

存储进口预测层次调和（Forecast Reconciliation）的结果。
每条记录对应一次调和运算，关联到具体的市场洞察报告。
"""

from __future__ import annotations

import datetime

from sqlalchemy import JSON, Column, DateTime, Float, Integer, String

from backend.src.db.base import Base


class ForecastReconciliation(Base):
    """预测调和结果持久化模型"""

    __tablename__ = "forecast_reconciliation"

    id = Column(Integer, primary_key=True, autoincrement=True)
    report_id = Column(String(64), nullable=False, index=True)  # 关联市场洞察报告
    algorithm = Column(String(32), nullable=False)  # proportional / ols / mint
    reconciled_forecasts = Column(JSON, nullable=False)  # {国家名: 校准后预测值}
    reconciled_total = Column(Float, nullable=False)
    scaling_factor = Column(Float, nullable=True)  # 仅 proportional
    ols_weights = Column(JSON, nullable=True)  # 仅 ols
    mint_cov_matrix = Column(JSON, nullable=True)  # 仅 mint
    reconciled_at = Column(
        DateTime,
        default=datetime.datetime.utcnow,
        nullable=False,
    )

    def __repr__(self) -> str:
        return (
            f"<ForecastReconciliation id={self.id} "
            f"report_id={self.report_id} algorithm={self.algorithm} "
            f"reconciled_total={self.reconciled_total}>"
        )
