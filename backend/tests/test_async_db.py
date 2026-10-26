"""
异步数据库层测试
================

测试异步 SQLAlchemy 配置、引擎和会话管理。
遵循 ADR-004: PostgreSQL + SQLAlchemy 集成决策。

运行方式：
    pytest backend/tests/test_async_db.py -v
"""

import sys
from pathlib import Path

import pytest

# 确保项目根目录在 sys.path 中
_PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))


# ━━━ 测试配置 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@pytest.fixture(autouse=True)
def _setup_test_env(tmp_path: Path, monkeypatch):
    """设置测试环境变量"""
    monkeypatch.setenv("APP_ENV", "testing")
    monkeypatch.setenv("DEBUG", "false")
    # 使用临时 SQLite 数据库进行测试
    db_path = str(tmp_path / "test_async.db")
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{db_path}")


# ━━━ 测试：配置加载 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestDatabaseConfig:
    """测试数据库配置"""

    def test_database_url_default_sqlite(self, tmp_path: Path, monkeypatch):
        """测试默认使用 SQLite"""
        monkeypatch.delenv("DATABASE_URL", raising=False)
        monkeypatch.setenv("DATABASE_DIR", str(tmp_path))

        from backend.src.shared.core.config import settings

        url = settings.DATABASE_URL
        assert "sqlite" in url or "aiosqlite" in url

    def test_database_url_postgres_with_credentials(self, monkeypatch):
        """测试 PostgreSQL URL 构建（带密码）"""
        # 必须清除现有的 DATABASE_URL
        monkeypatch.delenv("DATABASE_URL", raising=False)
        monkeypatch.setenv("POSTGRES_HOST", "localhost")
        monkeypatch.setenv("POSTGRES_PORT", "5432")
        monkeypatch.setenv("POSTGRES_USER", "testuser")
        monkeypatch.setenv("POSTGRES_PASSWORD", "testpass")
        monkeypatch.setenv("POSTGRES_DB", "testdb")

        # 重新加载配置以应用新环境变量
        import importlib

        import backend.src.shared.core.config

        _original_settings = backend.src.shared.core.config.settings
        importlib.reload(backend.src.shared.core.config)

        from backend.src.shared.core.config import settings

        try:
            url = settings.DATABASE_URL
            assert "postgresql" in url
            assert "testuser" in url
            assert "testpass" in url
            assert "localhost" in url
            assert "testdb" in url
        finally:
            # 恢复原始 settings 单例（避免 reload 生成的新实例污染后续测试）
            backend.src.shared.core.config.settings = _original_settings

    def test_database_url_from_env_override(self, monkeypatch):
        """测试环境变量 DATABASE_URL 优先级"""
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@host:5432/mydb")

        from backend.src.shared.core.config import _Settings

        settings = _Settings()
        url = settings.DATABASE_URL

        assert url == "postgresql+asyncpg://user:pass@host:5432/mydb"

    def test_sync_database_url(self, monkeypatch):
        """测试同步数据库 URL"""
        # 必须清除现有的 SYNC_DATABASE_URL 与 DATABASE_URL
        #
        # DATABASE_URL 的优先级高于 POSTGRES_* 拼装（显式覆盖优先），
        # 且自 2026-09-23 起 SYNC_DATABASE_URL 在未单独配置时会从
        # DATABASE_URL 派生 —— 若此处不清除 DATABASE_URL，断言的就不是
        # POSTGRES_* 分支而是派生分支。其兄弟用例
        # test_database_url_postgres_with_credentials 本来就清了，
        # 这里漏清过去不会报错（旧的 SYNC 逻辑不看 DATABASE_URL），
        # 属于被掩盖的不一致。
        monkeypatch.delenv("SYNC_DATABASE_URL", raising=False)
        monkeypatch.delenv("DATABASE_URL", raising=False)
        monkeypatch.setenv("POSTGRES_HOST", "localhost")
        monkeypatch.setenv("POSTGRES_USER", "testuser")
        monkeypatch.setenv("POSTGRES_PASSWORD", "testpass")
        monkeypatch.setenv("POSTGRES_DB", "testdb")

        # 重新加载配置以应用新环境变量
        import importlib

        import backend.src.shared.core.config

        _original_settings = backend.src.shared.core.config.settings
        importlib.reload(backend.src.shared.core.config)

        from backend.src.shared.core.config import settings

        try:
            url = settings.SYNC_DATABASE_URL
            # 同步 URL 应该是 postgresql:// 而不是 postgresql+asyncpg://
            assert url.startswith("postgresql://")
        finally:
            # 恢复原始 settings 单例（避免 reload 生成的新实例污染后续测试）
            backend.src.shared.core.config.settings = _original_settings


# ━━━ 测试：异步引擎 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestAsyncEngine:
    """测试异步引擎配置"""

    def test_async_engine_creation(self, tmp_path: Path, monkeypatch):
        """测试异步引擎创建"""
        db_url = f"sqlite+aiosqlite:///{tmp_path / 'test.db'}"
        monkeypatch.setenv("DATABASE_URL", db_url)

        from backend.src.db.async_engine import get_async_engine

        engine = get_async_engine()

        try:
            assert engine is not None
            # SQLite 不应该有 pool_size
            assert engine.pool is not None
        finally:
            # 清理（用独立 loop 避免 pytest-asyncio event loop 冲突）
            import asyncio

            loop = asyncio.new_event_loop()
            loop.run_until_complete(engine.dispose())
            loop.close()

    def test_async_engine_singleton(self, tmp_path: Path, monkeypatch):
        """测试引擎单例模式"""
        db_url = f"sqlite+aiosqlite:///{tmp_path / 'test.db'}"
        monkeypatch.setenv("DATABASE_URL", db_url)

        from backend.src.db import async_engine

        # 保存旧的引擎引用
        old_engine = async_engine._async_engine
        old_factory = async_engine._async_session_factory

        # 重置单例
        async_engine._async_engine = None
        async_engine._async_session_factory = None

        try:
            from backend.src.db.async_engine import get_async_engine, get_async_session_factory

            engine1 = get_async_engine()
            engine2 = get_async_engine()

            assert engine1 is engine2, "引擎应该是单例"

            factory1 = get_async_session_factory()
            factory2 = get_async_session_factory()

            assert factory1 is factory2, "会话工厂应该是单例"
        finally:
            # 清理
            async_engine._async_engine = old_engine
            async_engine._async_session_factory = old_factory
            if async_engine._async_engine:
                import asyncio

                loop = asyncio.new_event_loop()
                loop.run_until_complete(async_engine._async_engine.dispose())
                loop.close()


# ━━━ 测试：异步会话 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestAsyncSession:
    """测试异步会话管理"""

    @pytest.mark.asyncio
    async def test_get_async_db_dependency(self, tmp_path: Path, monkeypatch):
        """测试 FastAPI 依赖注入"""
        db_url = f"sqlite+aiosqlite:///{tmp_path / 'test.db'}"
        monkeypatch.setenv("DATABASE_URL", db_url)

        from backend.src.db.async_engine import get_async_db

        # 使用生成器
        gen = get_async_db()
        session = await gen.__anext__()

        try:
            assert session is not None
            assert session.execute is not None  # 验证是 AsyncSession
        finally:
            await gen.aclose()

    @pytest.mark.asyncio
    async def test_db_context_manager(self, tmp_path: Path, monkeypatch):
        """测试上下文管理器"""
        db_url = f"sqlite+aiosqlite:///{tmp_path / 'test.db'}"
        monkeypatch.setenv("DATABASE_URL", db_url)

        from backend.src.db.async_engine import get_db_context

        async with get_db_context() as session:
            assert session is not None
            # 验证可以执行查询
            from sqlalchemy import text

            result = await session.execute(text("SELECT 1 as value"))
            row = result.fetchone()
            assert row[0] == 1


# ━━━ 测试：基础仓储 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestBaseRepository:
    """测试基础仓储功能"""

    @pytest.mark.asyncio
    async def test_repository_crud_operations(self, tmp_path: Path, monkeypatch):
        """测试 CRUD 操作"""
        db_url = f"sqlite+aiosqlite:///{tmp_path / 'test.db'}"
        monkeypatch.setenv("DATABASE_URL", db_url)

        from sqlalchemy import String, Text
        from sqlalchemy.orm import Mapped, mapped_column

        from backend.src.db.async_engine import get_db_context
        from backend.src.db.base import Base
        from backend.src.shared.repositories.base import BaseRepository

        # 定义测试 Model
        class TestItem(Base):
            __tablename__ = "test_items"

            id: Mapped[int] = mapped_column(primary_key=True)
            name: Mapped[str] = mapped_column(String(100))
            description: Mapped[str | None] = mapped_column(Text, nullable=True)

        # 创建表
        from backend.src.db.async_engine import get_async_engine

        engine = get_async_engine()
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        try:
            # 测试 Repository
            class TestItemRepository(BaseRepository[TestItem]):
                def __init__(self):
                    super().__init__(TestItem)

            repo = TestItemRepository()

            # Create
            async with get_db_context() as db:
                entity = await repo.create(db, name="Test Item", description="A test")
                assert entity.id is not None
                assert entity.name == "Test Item"

            # Read
            async with get_db_context() as db:
                fetched = await repo.get_by_id(db, entity.id)
                assert fetched is not None
                assert fetched.name == "Test Item"

            # Update
            async with get_db_context() as db:
                result = await repo.update(db, entity.id, name="Updated Item")
                assert result.success
                assert result.entity is not None
                assert result.entity.name == "Updated Item"

            # Exists
            async with get_db_context() as db:
                exists = await repo.exists(db, entity.id)
                assert exists is True

            # Count
            async with get_db_context() as db:
                count = await repo.count(db)
                assert count >= 1

            # Delete
            async with get_db_context() as db:
                result = await repo.delete(db, entity.id)
                assert result.success

            # Verify deleted
            async with get_db_context() as db:
                fetched = await repo.get_by_id(db, entity.id)
                assert fetched is None
        finally:
            await engine.dispose()

    @pytest.mark.asyncio
    async def test_repository_pagination(self, tmp_path: Path, monkeypatch):
        """测试分页查询"""
        db_url = f"sqlite+aiosqlite:///{tmp_path / 'test.db'}"
        monkeypatch.setenv("DATABASE_URL", db_url)

        from sqlalchemy import String
        from sqlalchemy.orm import Mapped, mapped_column

        from backend.src.db.async_engine import get_async_engine, get_db_context
        from backend.src.db.base import Base
        from backend.src.shared.repositories.base import BaseRepository

        # 定义测试 Model
        class PageTestItem(Base):
            __tablename__ = "page_test_items"

            id: Mapped[int] = mapped_column(primary_key=True)
            name: Mapped[str] = mapped_column(String(100))

        # 创建表
        engine = get_async_engine()
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        try:
            # 创建测试数据
            class PageTestItemRepository(BaseRepository[PageTestItem]):
                def __init__(self):
                    super().__init__(PageTestItem)

            repo = PageTestItemRepository()

            # 插入 25 条数据
            async with get_db_context() as db:
                for i in range(25):
                    await repo.create(db, name=f"Item {i}")

            # 测试分页
            async with get_db_context() as db:
                # 第 1 页
                result = await repo.paginate(db, page=1, page_size=10)
                assert len(result.items) == 10
                assert result.total == 25
                assert result.total_pages == 3
                assert result.has_next is True
                assert result.has_prev is False

                # 第 2 页
                result = await repo.paginate(db, page=2, page_size=10)
                assert len(result.items) == 10
                assert result.has_next is True
                assert result.has_prev is True

                # 第 3 页（最后一页）
                result = await repo.paginate(db, page=3, page_size=10)
                assert len(result.items) == 5
                assert result.has_next is False
                assert result.has_prev is True
        finally:
            await engine.dispose()

    @pytest.mark.asyncio
    async def test_repository_bulk_operations(self, tmp_path: Path, monkeypatch):
        """测试批量操作"""
        db_url = f"sqlite+aiosqlite:///{tmp_path / 'test.db'}"
        monkeypatch.setenv("DATABASE_URL", db_url)

        from sqlalchemy import String
        from sqlalchemy.orm import Mapped, mapped_column

        from backend.src.db.async_engine import get_async_engine, get_db_context
        from backend.src.db.base import Base
        from backend.src.shared.repositories.base import BaseRepository

        # 定义测试 Model
        class BulkTestItem(Base):
            __tablename__ = "bulk_test_items"

            id: Mapped[int] = mapped_column(primary_key=True)
            name: Mapped[str] = mapped_column(String(100))

        # 创建表
        engine = get_async_engine()
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        try:

            class BulkTestItemRepository(BaseRepository[BulkTestItem]):
                def __init__(self):
                    super().__init__(BulkTestItem)

            repo = BulkTestItemRepository()

            # 批量创建
            entities = [BulkTestItem(name=f"Bulk Item {i}") for i in range(5)]
            async with get_db_context() as db:
                created = await repo.bulk_create(db, entities)
                assert len(created) == 5
                ids = [e.id for e in created]

            # 批量删除
            async with get_db_context() as db:
                count = await repo.bulk_delete(db, ids)
                assert count == 5
        finally:
            await engine.dispose()


# ━━━ 测试：URL 构建 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestAsyncURLBuilding:
    """测试异步 URL 构建"""

    def test_build_async_url_postgresql(self):
        """测试 PostgreSQL URL 转换"""
        from backend.src.db.async_engine import _build_async_url

        url = _build_async_url("postgresql://user:pass@localhost:5432/db")
        assert url == "postgresql+asyncpg://user:pass@localhost:5432/db"

    def test_build_async_url_sqlite(self):
        """测试 SQLite URL 转换"""
        from backend.src.db.async_engine import _build_async_url

        url = _build_async_url("sqlite:///path/to/db.db")
        assert url == "sqlite+aiosqlite:///path/to/db.db"

    def test_build_async_url_already_async(self):
        """测试已经是异步的 URL 保持不变"""
        from backend.src.db.async_engine import _build_async_url

        url = _build_async_url("postgresql+asyncpg://user:pass@localhost:5432/db")
        assert url == "postgresql+asyncpg://user:pass@localhost:5432/db"


# ━━━ 运行入口 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
# test comment
# test
