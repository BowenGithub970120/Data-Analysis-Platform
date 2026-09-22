"""
数据库注册表测试
===============
验证 DatabaseRegistry 的注册、引擎管理、会话、健康检查。
"""

import tempfile
from pathlib import Path

import pytest
from sqlalchemy import text

from backend.src.db.registry import DatabaseRegistry


class TestDatabaseRegistry:
    """DatabaseRegistry 核心功能测试"""

    def test_register_and_get_path(self):
        """注册数据库路径后可查询"""
        reg = DatabaseRegistry()
        test_path = Path("/tmp/test_register.db")
        reg.register("testdb", test_path)
        assert reg.get_path("testdb") == test_path

    def test_register_unknown_raises_keyerror(self):
        """查询未注册数据库抛出 KeyError"""
        reg = DatabaseRegistry()
        with pytest.raises(KeyError, match="unknown_db"):
            reg.get_path("unknown_db")

    def test_get_engine_creates_file_on_connect(self):
        """连接数据库时自动创建文件和目录"""
        with tempfile.TemporaryDirectory() as tmpdir:
            reg = DatabaseRegistry()
            db_path = Path(tmpdir) / "subdir" / "test.db"
            reg.register("testdb", db_path)

            assert not db_path.exists()

            engine = reg.get_engine("testdb")
            # create_engine 是惰性的，需实际连接才会创建文件
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))

            assert db_path.exists()
            assert engine is not None

    def test_get_engine_singleton(self):
        """同一名称多次获取引擎返回同一实例"""
        with tempfile.TemporaryDirectory() as tmpdir:
            reg = DatabaseRegistry()
            db_path = Path(tmpdir) / "singleton.db"
            reg.register("testdb", db_path)

            engine1 = reg.get_engine("testdb")
            engine2 = reg.get_engine("testdb")
            assert engine1 is engine2

    def test_get_session(self):
        """获取会话后可以执行 SQL"""
        with tempfile.TemporaryDirectory() as tmpdir:
            reg = DatabaseRegistry()
            db_path = Path(tmpdir) / "session_test.db"
            reg.register("testdb", db_path)

            with reg.get_session("testdb") as session:
                from sqlalchemy import text

                session.execute(text("CREATE TABLE IF NOT EXISTS test (id INTEGER PRIMARY KEY)"))
                session.execute(text("INSERT INTO test (id) VALUES (1)"))
                session.commit()

                result = session.execute(text("SELECT COUNT(*) FROM test")).scalar()
                assert result == 1

    def test_primary_path(self):
        """主数据库路径可设置"""
        reg = DatabaseRegistry()
        db_path = Path("/tmp/primary.db")
        reg.register("unified", db_path, is_primary=True)
        assert reg.primary_path == db_path

    def test_get_all_stats(self):
        """健康检查返回所有数据库状态"""
        with tempfile.TemporaryDirectory() as tmpdir:
            reg = DatabaseRegistry()
            db_path = Path(tmpdir) / "stats.db"
            reg.register("testdb", db_path)

            # 创建引擎之前
            stats_before = reg.get_all_stats()
            assert "testdb" in stats_before["databases"]
            assert not stats_before["databases"]["testdb"]["file_exists"]
            assert not stats_before["databases"]["testdb"]["engine_ready"]

            # 创建引擎并建立连接（触发文件创建）
            engine = reg.get_engine("testdb")
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))

            # 创建引擎之后
            stats_after = reg.get_all_stats()
            assert stats_after["databases"]["testdb"]["file_exists"]
            assert stats_after["databases"]["testdb"]["engine_ready"]
            assert stats_after["total_databases"] >= 1

    def test_dispose_all(self):
        """dispose_all 清理所有引擎"""
        with tempfile.TemporaryDirectory() as tmpdir:
            reg = DatabaseRegistry()
            db_path1 = Path(tmpdir) / "dispose1.db"
            db_path2 = Path(tmpdir) / "dispose2.db"
            reg.register("db1", db_path1)
            reg.register("db2", db_path2)

            reg.get_engine("db1")
            reg.get_engine("db2")

            reg.dispose_all()

            # 引擎和会话工厂已清空
            assert len(reg._engines) == 0
            assert len(reg._session_factories) == 0

    def test_repr(self):
        """__repr__ 显示数据库数量"""
        reg = DatabaseRegistry()
        assert "0 databases" in repr(reg)

        reg.register("db1", Path("/tmp/db1.db"))
        assert "1 databases" in repr(reg)


class TestGetAllStatsEngineReadiness:
    """get_all_stats 的 engine_ready 语义（2026-09-12 修复：未用过 ≠ 不健康）"""

    def test_unused_existing_db_is_ready(self):
        """文件存在但引擎从未创建 → 应构建引擎并探活为 ready（而非误报 degraded）"""
        import tempfile

        from backend.src.db.registry import DatabaseRegistry

        with tempfile.TemporaryDirectory() as tmpdir:
            reg = DatabaseRegistry()
            db_path = Path(tmpdir) / "unused.db"
            db_path.write_bytes(b"")  # SQLite 空库文件
            reg.register("unused_db", db_path)

            stats = reg.get_all_stats()
            entry = stats["databases"]["unused_db"]
            assert entry["engine_ready"] is True, entry
            assert entry["file_exists"] is True
            # 引擎已被缓存，后续 readyz 不再重建
            assert "unused_db" in reg._engines

    def test_missing_db_file_is_unhealthy(self):
        """文件缺失 → unhealthy，且不得 materialize 出空文件"""
        import tempfile

        from backend.src.db.registry import DatabaseRegistry

        with tempfile.TemporaryDirectory() as tmpdir:
            reg = DatabaseRegistry()
            missing = Path(tmpdir) / "ghost.db"
            reg.register("ghost_db", missing)

            stats = reg.get_all_stats()
            entry = stats["databases"]["ghost_db"]
            assert entry["engine_ready"] is False
            assert entry["file_exists"] is False
            assert not missing.exists()  # 不应创建空文件
