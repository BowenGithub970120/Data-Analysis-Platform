"""
Market Sktime ORM Models
========================
持久化 sktime 模块的全部状态，替代内存字典注册表。

表：
  - sktime_model_records: 模型训练记录
  - sktime_prediction_records: 预测结果记录
  - sktime_versions: 版本快照
  - sktime_bias_reviews: 偏差审查记录
  - sktime_templates: 参数模板
  - sktime_impulse_scenarios: 脉冲场景
"""

from sqlalchemy import Column, Float, Index, Integer, String, Text

from backend.src.db.base import Base


class SktimeModelRecord(Base):
    """模型训练记录 — 替代 MODEL_REGISTRY"""

    __tablename__ = "sktime_model_records"

    model_id = Column(String, primary_key=True)
    dataset_name = Column(String(100), nullable=False, index=True)
    series_name = Column(String(100), nullable=False)
    model_name = Column(String(80), nullable=False, index=True)
    model_label = Column(String(120), default="")
    frequency = Column(String(10), default="M")
    forecast_horizon = Column(Integer, default=6)
    timestamps_json = Column(Text, default="[]")  # JSON array
    values_json = Column(Text, default="[]")  # JSON array
    best_params_json = Column(Text, default="{}")  # JSON object
    metrics_json = Column(Text, default="{}")  # JSON object
    finance_metrics_json = Column(Text, default="{}")  # JSON object
    params_json = Column(Text, default="{}")  # JSON object (含 __exogenous_columns__)
    artifact_path = Column(String(500), default="")
    user_id = Column(String, index=True)
    tenant_id = Column(String)
    fitted_at = Column(String(30), nullable=False)

    __table_args__ = (Index("idx_sktime_model_dataset_fitted", "dataset_name", "fitted_at"),)


class SktimePredictionRecord(Base):
    """预测结果记录 — 替代 PREDICTION_REGISTRY"""

    __tablename__ = "sktime_prediction_records"

    prediction_id = Column(String, primary_key=True)
    model_id = Column(String, nullable=False, index=True)
    dataset_name = Column(String(100), default="")
    series_name = Column(String(100), default="")
    horizon = Column(Integer, default=6)
    prediction_points_json = Column(Text, default="[]")
    confidence_interval_json = Column(Text, default="[]")
    summary_json = Column(Text, default="{}")
    history_json = Column(Text, default="[]")  # 历史序列点
    created_at = Column(String(30), nullable=False)

    __table_args__ = (Index("idx_sktime_pred_model_created", "model_id", "created_at"),)


class SktimeVersion(Base):
    """版本快照 — 替代 VERSION_REGISTRY"""

    __tablename__ = "sktime_versions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    result_id = Column(String, nullable=False, index=True)
    version_id = Column(String, nullable=False)
    version_label = Column(String(120), default="")
    target_month = Column(String(20), default="")
    data_cutoff_date = Column(String(20), default="")
    model_summary_json = Column(Text, default="{}")
    forecast_snapshot_json = Column(Text, default="{}")
    scenario_snapshot_json = Column(Text, default="[]")
    adopted = Column(Integer, default=1)
    note = Column(Text, default="")
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30))

    __table_args__ = (Index("idx_sktime_version_result_id", "result_id"),)


class SktimeBiasReview(Base):
    """偏差审查 — 替代 BIAS_REVIEW_REGISTRY"""

    __tablename__ = "sktime_bias_reviews"

    review_id = Column(String, primary_key=True)
    version_id = Column(String, index=True)
    target_month = Column(String(20), default="")
    model_name = Column(String(120), default="")
    predicted_value = Column(Float, default=0.0)
    actual_value = Column(Float)
    error_value = Column(Float)
    abs_error_value = Column(Float)
    ape = Column(Float)
    direction = Column(String(10), default="flat")
    root_causes_json = Column(Text, default="[]")
    notes = Column(Text, default="")
    improvement_actions_json = Column(Text, default="[]")
    reviewed_at = Column(String(30))

    __table_args__ = (Index("idx_sktime_bias_version", "version_id"),)


class SktimeTemplate(Base):
    """参数模板 — 替代 TEMPLATE_REGISTRY"""

    __tablename__ = "sktime_templates"

    id = Column(String, primary_key=True)
    name = Column(String(100), nullable=False)
    model_key = Column(String(80), nullable=False, index=True)
    params_json = Column(Text, default="{}")
    visibility = Column(String(20), default="private")
    user_id = Column(String, index=True)
    tenant_id = Column(String)
    created_at = Column(String(30), nullable=False)


class SktimeImpulseScenario(Base):
    """脉冲场景 — 替代 IMPULSE_SCENARIO_REGISTRY"""

    __tablename__ = "sktime_impulse_scenarios"

    id = Column(String, primary_key=True)
    name = Column(String(100), nullable=False)
    model_key = Column(String(80), nullable=False, index=True)
    visibility = Column(String(20), default="private")
    params_json = Column(Text, default="{}")
    user_id = Column(String, index=True)
    tenant_id = Column(String)
    created_at = Column(String(30), nullable=False)
