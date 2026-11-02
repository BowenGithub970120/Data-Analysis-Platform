"""
量化策略 ORM Models
===================
对应原表 quant_strategies + quant_strategy_versions（已迁移至 data/app/unified.db）
"""

from sqlalchemy import (
    Column,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from backend.src.db.engine import Base


class Strategy(Base):
    __tablename__ = "quant_strategies"

    id = Column(String, primary_key=True)
    user_id = Column(String, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    description = Column(Text, default="")
    code = Column(Text, default="")
    params = Column(Text, default="{}")
    asset_class = Column(String(20), default="stock")
    status = Column(String(20), default="draft")
    tags = Column(Text, default="[]")
    template_id = Column(String)
    latest_evaluation = Column(Text)
    score = Column(Float)
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30), nullable=False)

    # ── 策略体系统一（2026-10-29，形态 B：DB 为唯一真源）────────────────────
    # owner_scope: system = 由 library/ 目录导入的预置策略（全局只读）
    #              user   = 用户自建/派生策略（可编辑、可删除）
    owner_scope = Column(String(16), default="user")
    # origin: library = 原磁盘目录导入 / builtin = 代码内注册表 / user = 用户新建
    origin = Column(String(16), default="user")
    # source_ref: 溯源标识（library 目录名或内置注册键），用于幂等导入与来源展示
    source_ref = Column(String(120))
    # 从 library config.yaml / _STRATEGY_OVERRIDES 导入的分类与适用范围元数据
    category = Column(String(40), default="")
    asset_scope = Column(String(40), default="")
    requires_special_data = Column(Integer, default=0)
    data_profile = Column(String(40), default="")
    # 预置策略的完整说明文档（library/<dir>/README.md 原文）
    # 2026-11-02：README 纳入 DB，与 code/params 同源于 library/ 种子，
    # 使「策略库」在 DB 内自洽 —— 运行时端点不再回读文件系统。
    readme = Column(Text, default="")
    # 运行时类型：standard / signal_adapter / demo_strategy / single_feed_multi_period
    # 前端据此区分「演示策略」并在回测配置里给出提示，不可缺。
    runtime_type = Column(String(40), default="standard")
    # 回测所需的行情列清单（JSON 数组文本）；特殊数据策略据此校验上传列。
    required_columns = Column(Text, default="")
    # 作者（config.yaml 的 strategy.author）；预置库中来源各异，用于展示署名。
    author = Column(String(120), default="")
    # 软删除：非空即视为已删除，查询需过滤 deleted_at IS NULL
    deleted_at = Column(String(30))

    # 关系
    versions = relationship(
        "StrategyVersion",
        back_populates="strategy",
        cascade="all, delete-orphan",
        order_by="StrategyVersion.created_at.desc()",
    )

    __table_args__ = (Index("idx_quant_strategies_user_updated", "user_id", "updated_at"),)


class StrategyVersion(Base):
    __tablename__ = "quant_strategy_versions"

    id = Column(String, primary_key=True)
    strategy_id = Column(String, ForeignKey("quant_strategies.id", ondelete="CASCADE"), nullable=False)
    version_name = Column(String(80), nullable=False)
    code = Column(Text, default="")
    params = Column(Text, default="{}")
    summary = Column(Text, default="")
    is_default = Column(Integer, default=0)
    created_at = Column(String(30), nullable=False)

    # 关系
    strategy = relationship("Strategy", back_populates="versions")

    __table_args__ = (Index("idx_quant_strategy_versions_strategy_created", "strategy_id", "created_at"),)
