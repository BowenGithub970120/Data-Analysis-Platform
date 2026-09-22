"""
因子定义 ORM 模型
==================

存储用户自定义因子定义（公式/类代码），支持保存、复用、版本管理。
"""

from sqlalchemy import Column, Float, Index, Integer, String, Text

from backend.src.db.base import Base


class FactorDefinition(Base):
    """因子定义表 — 存储公式/类代码，供复用和版本管理"""

    __tablename__ = "factor_definitions"

    id = Column(String, primary_key=True)
    user_id = Column(String, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    description = Column(Text, default="")
    category = Column(String(50), default="custom")  # custom / builtin / imported
    code_type = Column(String(20), nullable=False)  # Python / 公式 / builtin
    code = Column(Text, default="")  # 公式文本 或 Python 类代码
    direction = Column(String(10), default="正向")  # 正向 / 负向
    builtin_name = Column(String(80))  # 内置因子名称（code_type=builtin 时）
    asset_class = Column(String(20), default="stock")  # stock / future / option
    version = Column(Integer, default=1)
    tags = Column(Text, default="[]")  # JSON 数组
    # 分析摘要（最新一次分析结果的 IC 均值，方便列表展示排序）
    latest_ic_mean = Column(Float)
    latest_icir = Column(Float)
    latest_grade = Column(String(5))  # A/B/C/D/E
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30), nullable=False)

    __table_args__ = (
        Index("idx_factor_def_user_updated", "user_id", "updated_at"),
        Index("idx_factor_def_category", "category"),
    )
