"""Shipping 海运运价模块 —— cattle_global DDD 架构。

将原有的 shipping 模块（独立 SQLite 数据库 shipping_freight.db）迁移到
cattle_global 架构下，采用领域驱动设计的分层结构。

模块结构：
- domain/     —— 领域实体、值对象、仓储接口（纯 Python，无框架依赖）
- db/         —— ORM 模型（SQLAlchemy 2.0 Mapped）
- api/        —— FastAPI 路由与 Schema
- application/     —— 应用服务（占位）
- infrastructure/  —— 基础设施（Collector、Adapter、Repository 实现）
"""
