"""
SQLAlchemy ORM 基类定义
=======================

为所有 ORM 模型提供统一的基类。
支持同步和异步 SQLAlchemy 两种模式。

使用方式：
    from backend.src.db.base import Base

    class User(Base):
        __tablename__ = "users"
        id = Column(Integer, primary_key=True)
        name = Column(String(100))

设计原则：
1. 声明式 ORM：使用 __tablename__ 和 Column 定义
2. 类型注解：使用 Mapped 类型获得更好的 IDE 支持
3. 统一基类：所有模型继承 Base，方便统一管理
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """
    所有 ORM 模型的基类

    使用声明式 ORM 模式，支持：
    - 同步 SQLAlchemy（engine.py）
    - 异步 SQLAlchemy（async_engine.py）

    注意：
        - 模型定义后需要 import 到 backend.src.db 以注册到 Base.metadata
        - 表创建使用 Base.metadata.create_all(bind=engine)
    """

    __table_args__ = {"extend_existing": True}  # 允许重新定义已存在的表
