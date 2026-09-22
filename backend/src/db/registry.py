"""
数据库注册表 — 统一管理多 SQLite 连接
=====================================

提供引擎级连接管理、会话工厂、健康检查。
兼容旧版直接 sqlite3.connect 模式，不强制迁移。

用法：
    from backend.src.db.registry import registry

    # 注册数据库
    registry.register("unified", Path("data/app/unified.db"))
    registry.register("logs", Path("data/app/logs.db"))

    # 获取会话
    with registry.get_session("unified") as session:
        result = session.execute(select(User))

    # 健康检查
    stats = registry.get_all_stats()
"""

import logging
import time
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

logger = logging.getLogger(__name__)

# ═══════════════════════════════════════════════════════════════════════════════
# SQLite PRAGMA 优化（所有 SQLite 连接共享）
# ═══════════════════════════════════════════════════════════════════════════════

DB_SLOW_QUERY_THRESHOLD = 1.0  # 慢查询阈值（秒）


def _apply_sqlite_pragmas(dbapi_conn, _connection_record):
    """SQLite 性能优化 PRAGMA，在每次连接时执行。"""
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA busy_timeout=30000")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA cache_size=-64000")  # 64MB
    cursor.close()


def _setup_slow_query_logging(engine: Engine) -> None:
    """为引擎添加慢查询日志监听（before_cursor_execute + after_cursor_execute）。

    当查询执行时间超过 DB_SLOW_QUERY_THRESHOLD 时记录 WARNING 日志。
    """
    query_start: dict[int, float] = {}

    @event.listens_for(engine, "before_cursor_execute", named=True)
    def _before_cursor_execute(**kw):
        conn = kw["conn"]
        query_start[id(conn)] = time.perf_counter()

    @event.listens_for(engine, "after_cursor_execute", named=True)
    def _after_cursor_execute(**kw):
        conn = kw["conn"]
        start = query_start.pop(id(conn), None)
        if start is None:
            return
        duration = time.perf_counter() - start
        if duration >= DB_SLOW_QUERY_THRESHOLD:
            statement = str(kw.get("statement", ""))[:200]  # 截断长 SQL
            params = kw.get("parameters")
            logger.warning(
                "慢查询: %.2fs | %s | params=%s",
                duration,
                statement,
                str(params)[:200] if params else "()",
            )


# ═══════════════════════════════════════════════════════════════════════════════
# DatabaseRegistry
# ═══════════════════════════════════════════════════════════════════════════════


class DatabaseRegistry:
    """统一管理多 SQLite 数据库引擎与会话。

    支持注册命名数据库，按需创建引擎，提供线程安全的会话管理。
    所有已注册数据库可通过 get_all_stats() 获取健康状态。
    """

    def __init__(self) -> None:
        self._engines: dict[str, Engine] = {}
        self._session_factories: dict[str, sessionmaker] = {}
        self._db_paths: dict[str, Path] = {}

    # ── 注册 ──────────────────────────────────────────────────────────────────

    def register(self, name: str, db_path: Path, *, is_primary: bool = False) -> None:
        """注册一个数据库路径。

        Args:
            name: 逻辑名称（如 "unified", "logs", "alerts"）
            db_path: 数据库文件路径
            is_primary: 是否为主数据库（仅标记，不影响行为）
        """
        self._db_paths[name] = db_path
        if is_primary:
            self._db_paths["__primary__"] = db_path
        logger.debug("[DBRegistry] 已注册: %s → %s", name, db_path)

    # ── 引擎 ──────────────────────────────────────────────────────────────────

    def get_engine(self, name: str) -> Engine:
        """获取或创建数据库引擎（惰性初始化）。

        Args:
            name: 注册时使用的逻辑名称

        Returns:
            SQLAlchemy Engine 实例

        Raises:
            KeyError: 数据库未注册
        """
        if name not in self._db_paths:
            raise KeyError(f"数据库 '{name}' 未注册。可用: {list(self._db_paths.keys())}")

        if name not in self._engines:
            db_path = self._db_paths[name]
            db_path.parent.mkdir(parents=True, exist_ok=True)
            url = f"sqlite:///{db_path}"

            engine = create_engine(
                url,
                connect_args={"check_same_thread": False},
                poolclass=NullPool,
                pool_pre_ping=True,
            )
            event.listen(engine, "connect", _apply_sqlite_pragmas)
            _setup_slow_query_logging(engine)
            self._engines[name] = engine
            logger.info("[DBRegistry] 引擎已创建: %s (%s)", name, db_path)

        return self._engines[name]

    # ── 会话工厂 ──────────────────────────────────────────────────────────────

    def get_session_factory(self, name: str) -> sessionmaker:
        """获取或创建会话工厂（惰性初始化）。"""
        if name not in self._session_factories:
            engine = self.get_engine(name)
            self._session_factories[name] = sessionmaker(
                autocommit=False,
                autoflush=False,
                bind=engine,
            )
        return self._session_factories[name]

    # ── 会话上下文管理器 ─────────────────────────────────────────────────────

    @contextmanager
    def get_session(self, name: str) -> Generator[Session, None, None]:
        """获取数据库会话（上下文管理器）。

        用法：
            with registry.get_session("unified") as session:
                result = session.execute(select(User))

        注意：会话在退出时自动关闭，不自动提交。
        """
        factory = self.get_session_factory(name)
        session = factory()
        try:
            yield session
        finally:
            session.close()

    # ── 路径查询 ──────────────────────────────────────────────────────────────

    def get_path(self, name: str) -> Path:
        """获取已注册数据库的文件路径。"""
        if name not in self._db_paths:
            raise KeyError(f"数据库 '{name}' 未注册")
        return self._db_paths[name]

    @property
    def primary_path(self) -> Path | None:
        """主数据库路径（如果有设置）。"""
        return self._db_paths.get("__primary__")

    # ── 健康检查 ──────────────────────────────────────────────────────────────

    def get_all_stats(self) -> dict:
        """获取所有已注册数据库的健康状态。

        Returns:
            {
                "databases": {
                    "unified": {"path": "...", "engine_ready": True, "file_exists": True, "file_size_mb": 1.5},
                    "logs": {"path": "...", "engine_ready": True, "file_exists": True, "file_size_mb": 0.3},
                },
                "total_databases": 2,
            }
        """
        db_stats = {}
        for name, db_path in self._db_paths.items():
            if name == "__primary__":
                continue

            # 文件是否存在
            file_exists = db_path.exists()
            file_size_mb = round(db_path.stat().st_size / (1024 * 1024), 2) if file_exists else 0

            # 引擎状态（懒创建语义：未实例化 ≠ 不健康）
            # 旧实现 `name in self._engines` 会把"从未被用过的库"全部误报为不健康，
            # 导致 /readyz 恒为 degraded（2026-09-12 修复）。这里改为：文件存在才
            # 构建引擎并真实探活；文件缺失直接判不健康（且不 materialize 新文件）。
            engine_ready = False
            if file_exists:
                try:
                    engine = self.get_engine(name)
                    with engine.connect() as conn:
                        conn.execute(text("SELECT 1"))
                    engine_ready = True
                except Exception as _exc:
                    logger.exception("Suppressed error in registry")
                    engine_ready = False

            db_stats[name] = {
                "path": str(db_path),
                "engine_ready": engine_ready,
                "file_exists": file_exists,
                "file_size_mb": file_size_mb,
            }

        return {
            "databases": db_stats,
            "total_databases": len(db_stats),
        }

    # ── 生命周期 ──────────────────────────────────────────────────────────────

    def dispose_all(self) -> None:
        """关闭所有引擎连接池（应用关闭时调用）。"""
        for name, engine in self._engines.items():
            logger.info("[DBRegistry] 释放引擎: %s", name)
            engine.dispose()
        self._engines.clear()
        self._session_factories.clear()

    def __repr__(self) -> str:
        return f"<DatabaseRegistry: {len(self._db_paths)} databases>"


# ═══════════════════════════════════════════════════════════════════════════════
# 全局单例
# ═══════════════════════════════════════════════════════════════════════════════

registry = DatabaseRegistry()
