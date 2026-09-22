"""
Market Insight Forecast Versions ORM Model
==========================================
替代 market_insight_forecast_versions.json 文件存储。

将版本数据持久化到 unified.db，解决：
  - 并发写入丢失数据
  - 无事务保证
  - 数据量增长后性能劣化
"""

from sqlalchemy import Column, Float, Index, Integer, String, Text

from backend.src.db.base import Base


class MarketInsightForecastVersion(Base):
    """Insight 预测版本 — 替代 forecast_versions.json"""

    __tablename__ = "market_insight_forecast_versions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    version_id = Column(String, nullable=False, unique=True, index=True)
    version_label = Column(String(120), default="")
    target_month = Column(String(20), default="")
    model_name = Column(String(80), default="")
    model_mode = Column(String(20), default="auto")
    data_cutoff_date = Column(String(20), default="")
    point_forecast = Column(Float, default=0.0)
    lower_bound = Column(Float)
    upper_bound = Column(Float)
    confidence_level = Column(Float, default=0.9)
    backtest_mape = Column(Float)
    sample_size = Column(Integer)
    is_autoregressive = Column(Integer, default=0)
    adopted = Column(Integer, default=1)
    note = Column(Text, default="")
    extra_json = Column(Text, default="{}")  # 扩展字段（场景快照、参数等）
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30))

    __table_args__ = (Index("idx_mi_version_created", "created_at"),)
