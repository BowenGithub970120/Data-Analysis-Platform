# ADR-004: PostgreSQL + SQLAlchemy 集成准备

## Status

**Accepted** ✅ (~~Proposed~~ → **Accepted**)

## Context

### 现状分析

当前系统使用以下数据库架构：

1. **SQLite 为主**：每个业务域使用独立的 SQLite 数据库文件
   - `quant_strategy.db` - 策略管理
   - `quant_paper.db` - 模拟交易
   - `roujiaosuo_products.db` - 市场数据
   - 等多个独立数据库文件

2. **同步 SQLAlchemy**：`backend/db/engine.py` 已实现基础 SQLAlchemy 集成
   - 使用同步 `create_engine()` 和 `sessionmaker()`
   - 已建立 `Base` 声明式基类
   - 已有 `get_db()` FastAPI 依赖注入

3. **分层架构需求**：
   - Phase 2 已验证 Router → Service → Repository 分层架构
   - Phase 3 Strategy 业务域需要更强的数据一致性保证
   - 未来可能需要水平扩展和连接池管理

### 面临的问题

| 问题            | 影响                                 |
| --------------- | ------------------------------------ |
| SQLite 并发限制 | 多线程/多进程场景下写锁竞争          |
| 连接管理分散    | 每个业务域独立管理数据库连接         |
| 难以水平扩展    | SQLite 不支持真正的客户端-服务器模式 |
| 缺乏连接池      | 无法复用数据库连接，高并发性能差     |
| 异步支持缺失    | FastAPI 异步优势无法发挥             |

### 约束条件

1. **向后兼容**：必须支持现有的 SQLite 模式作为开发/测试环境
2. **零停机迁移**：不能破坏现有功能
3. **环境一致性**：开发/测试/生产环境使用相同的 ORM 接口
4. **最小改动**：优先扩展现有架构，而非重写

---

## Decision

### 核心技术决策

#### 1. 数据库选型：PostgreSQL

**选择理由**：

- ✅ 成熟的 ACID 事务支持
- ✅ 优秀的并发处理能力（MVCC）
- ✅ 丰富的索引类型（JSON、B-tree、GiST 等）
- ✅ 连接池内置支持（PgBouncer 生态）
- ✅ 团队已有使用经验
- ✅ 开源且免费

**替代方案考虑**：| 方案 | 优势 | 劣势 | |------|------|------| | MySQL | 广泛使用 | JSON 支持较弱 | | SQLite | 零配置 | 并发差 | | MongoDB | 文档存储 | 关系查询弱 |

#### 2. ORM 选型：SQLAlchemy 2.0 (异步支持)

**选择理由**：

- ✅ 已有 `backend/db/engine.py` 基础
- ✅ SQLAlchemy 2.0 原生异步支持 (`async_sessionmaker`)
- ✅ 声明式 ORM + Core 双模式
- ✅ 成熟的 Alembic 迁移工具
- ✅ 团队已有 SQLAlchemy 经验

#### 3. 异步架构决策

**采用双轨模式**：

- **生产环境**：PostgreSQL + asyncpg（异步驱动）
- **开发/测试**：SQLite + aiosqlite（异步驱动）

**关键优势**：

1. 充分利用 FastAPI 的异步能力
2. 连接池复用，减少连接开销
3. 非阻塞 I/O，提升并发性能
4. 与现有同步代码渐进式迁移

---

## Technical Implementation

### 目录结构

```
backend/
├── db/
│   ├── __init__.py              # 导出公共接口
│   ├── engine.py                # 同步引擎（保留，兼容旧代码）
│   ├── async_engine.py          # 新增：异步引擎配置
│   ├── session.py               # 新增：会话工厂
│   └── base.py                  # 新增：ORM 基类
│
├── models/
│   └── strategy/                 # 策略模型
│       └── __init__.py
│
├── repositories/
│   └── strategy/                # 策略仓储
│       ├── __init__.py
│       └── strategy_repository.py
│
└── services/
    └── strategy/                # 策略服务
        ├── __init__.py
        └── strategy_service.py
```

### 核心配置

```python
# backend/core/config.py 扩展

class _Settings:
    # ━━━ PostgreSQL 配置 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    POSTGRES_HOST: str = os.environ.get("POSTGRES_HOST", "localhost")
    POSTGRES_PORT: int = int(os.environ.get("POSTGRES_PORT", "5432"))
    POSTGRES_USER: str = os.environ.get("POSTGRES_USER", "art_user")
    POSTGRES_PASSWORD: str = os.environ.get("POSTGRES_PASSWORD", "")
    POSTGRES_DB: str = os.environ.get("POSTGRES_DB", "art_quant")

    # 数据库 URL（支持环境变量覆盖）
    @property
    def DATABASE_URL(self) -> str:
        return os.environ.get(
            "DATABASE_URL",
            f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @property
    def SYNC_DATABASE_URL(self) -> str:
        """同步数据库 URL（用于迁移工具）"""
        return os.environ.get(
            "SYNC_DATABASE_URL",
            f"postgresql://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )
```

### 异步引擎配置

```python
# backend/db/async_engine.py

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from backend.core.config import settings

# ━━━ 异步引擎 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_async_engine: AsyncEngine | None = None
_async_session_factory: async_sessionmaker[AsyncSession] | None = None


def get_async_engine() -> AsyncEngine:
    """获取或创建异步引擎（单例）"""
    global _async_engine
    if _async_engine is None:
        _async_engine = create_async_engine(
            settings.DATABASE_URL,
            echo=settings.DEBUG,
            pool_pre_ping=True,
            pool_size=10,
            max_overflow=20,
            pool_recycle=3600,
        )
    return _async_engine


def get_async_session_factory() -> async_sessionmaker[AsyncSession]:
    """获取或创建异步会话工厂（单例）"""
    global _async_session_factory
    if _async_session_factory is None:
        engine = get_async_engine()
        _async_session_factory = async_sessionmaker(
            bind=engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
            autocommit=False,
        )
    return _async_session_factory


async def close_async_engine() -> None:
    """关闭异步引擎（应用关闭时调用）"""
    global _async_engine, _async_session_factory
    if _async_engine is not None:
        await _async_engine.dispose()
        _async_engine = None
        _async_session_factory = None
```

### 会话依赖注入

```python
# backend/db/session.py

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.async_engine import get_async_session_factory


async def get_async_db() -> AsyncSession:
    """FastAPI 依赖注入：每个请求一个独立异步会话"""
    factory = get_async_session_factory()
    async with factory() as session:
        try:
            yield session
        finally:
            await session.close()


# 类型别名，方便使用
AsyncDbSession = Annotated[AsyncSession, Depends(get_async_db)]
```

---

## Consequences

### 正面影响

| 影响             | 说明                               |
| ---------------- | ---------------------------------- |
| **并发能力提升** | PostgreSQL MVCC 支持真正的并发读写 |
| **性能优化**     | 连接池复用减少连接建立开销         |
| **异步支持**     | 充分利用 FastAPI 异步优势          |
| **可扩展性**     | 支持水平扩展和多实例部署           |
| **数据一致性**   | 外键约束和事务支持增强             |
| **运维友好**     | 标准化监控、备份、高可用方案       |

### 负面影响

| 影响           | 说明                              |
| -------------- | --------------------------------- |
| **运维复杂度** | 需要部署 PostgreSQL 服务          |
| **本地开发**   | 需要安装 PostgreSQL 或使用 Docker |
| **迁移成本**   | 从 SQLite 迁移数据需要脚本        |
| **连接字符串** | 需要管理敏感信息（密码）          |

### 迁移策略

1. **阶段一（当前）**：仅实现基础设施，不迁移数据
2. **阶段二**：Strategy 域作为试点，使用双写模式
3. **阶段三**：验证稳定性后，逐步废弃旧 SQLite

---

## Implementation Plan

### 阶段一：基础设施 ✅ 已完成

- [x] 创建 `backend/db/async_engine.py` 异步引擎配置
- [x] 创建 `backend/db/session.py` 会话依赖注入
- [x] 更新 `backend/core/config.py` 添加 PostgreSQL 配置
- [x] 创建 `backend/db/base.py` ORM 基类
- [x] 创建基础 Repository 模板

### 阶段二：Strategy 域试点 📋 待开始

- [ ] 创建 `backend/models/strategy/` SQLAlchemy 模型
- [ ] 创建 `backend/repositories/strategy/strategy_repository.py`
- [ ] 创建 `backend/services/strategy/strategy_service.py`
- [ ] 创建 `backend/routers/quant/strategy_v2_router.py`
- [ ] 编写单元测试

### 阶段三：数据迁移 📋 待规划

- [ ] 编写 SQLite → PostgreSQL 迁移脚本
- [ ] 验证数据完整性
- [ ] 更新部署文档

---

## References

- [SQLAlchemy 2.0 Async Documentation](https://docs.sqlalchemy.org/en/20/orm/extensions/async.html)
- [PostgreSQL vs SQLite Comparison](https://www.postgresql.org/docs/current/features.html)
- [ADR-003: 分层架构演进](./ADR-003-layered-architecture.md)
