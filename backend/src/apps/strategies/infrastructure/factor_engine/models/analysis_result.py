"""
因子分析结果 ORM 模型
======================

存储因子分析的完整结果，支持历史回溯、对比、版本追踪。
分析结果详情以 JSON 字符串存储（ic_summary / group_stats / charts_json），
方便直接序列化返回前端。
"""

from sqlalchemy import Column, Float, Index, Integer, String, Text

from backend.src.db.base import Base


class FactorAnalysisResult(Base):
    """因子分析结果表 — 完整存储 IC / 分组回测 / 图表数据"""

    __tablename__ = "factor_analysis_results"

    id = Column(String, primary_key=True)
    user_id = Column(String, nullable=False, index=True)
    factor_id = Column(String, index=True)  # 关联 FactorDefinition.id（可选）
    factor_name = Column(String(100), nullable=False)
    # ── 分析参数 ──────────────────────────────────────────────
    group_cnt = Column(Integer, default=5)
    period = Column(Integer, default=1)
    predict_direction = Column(Integer, default=0)  # 0=正向, 1=负向
    preprocess_outlier = Column(String(20), default="3std")
    preprocess_standardize = Column(String(20), default="zscore")
    preprocess_neutralize = Column(String(30))  # None / market_value / industry
    # ── 数据范围 ──────────────────────────────────────────────
    start_date = Column(String(12))
    end_date = Column(String(12))
    symbol_count = Column(Integer)  # 标的数量
    date_count = Column(Integer)  # 交易日数量
    # ── IC 汇总（冗余存储，便于列表筛选排序）──────────────────
    ic_mean = Column(Float)
    ic_std = Column(Float)
    ic_ir = Column(Float)
    rank_ic_mean = Column(Float)
    rank_ic_std = Column(Float)
    icir = Column(Float)  # Rank IC IR
    t_stat = Column(Float)
    p_value = Column(Float)
    monotonicity = Column(Float)
    p_ic_positive = Column(Float)  # P(IC>0.02)
    p_ic_negative = Column(Float)  # P(IC<-0.02)
    # ── 多空组合汇总 ──────────────────────────────────────────
    ls_annual_return = Column(Float)
    ls_max_drawdown = Column(Float)
    ls_sharpe = Column(Float)
    # ── 完整结果（JSON）──────────────────────────────────────
    ic_summary = Column(Text)  # JSON: IC 全量统计
    group_stats = Column(Text)  # JSON: 分组统计
    ic_decay = Column(Text)  # JSON: IC 衰减
    ic_autocorr = Column(Text)  # JSON: IC 自相关
    charts_json = Column(Text)  # JSON: ECharts 图表配置
    # ── 元信息 ────────────────────────────────────────────────
    grade = Column(String(5))  # A/B/C/D/E（基于 ICIR 自动评级）
    notes = Column(Text, default="")
    created_at = Column(String(30), nullable=False)

    __table_args__ = (
        Index("idx_far_user_factor", "user_id", "factor_name"),
        Index("idx_far_factor_date", "factor_name", "start_date", "end_date"),
        Index("idx_far_grade", "grade"),
    )
