"""
SQLAlchemy 同步引擎与会话管理
================================

**ADR-034：SQLite 是唯一真相源。**

本模块历史上被设计为「SQLite / PostgreSQL 双轨」，并配套 `migrate_to_pg.py` 与
`timescaledb_setup.py` 两个迁移脚本。该路线已于 2026-09-25 正式否决，两个脚本已删除。

为什么不迁 PostgreSQL：
- 「PostgreSQL 双轨 / Phase 8 生产级并发」从未真正接线。docker-compose 里的 timescaledb
  容器即便启动，应用侧 settings.SYNC_DATABASE_URL 仍回落 SQLite，两者互相矛盾；settings 的
  POSTGRES_* 与 compose 的 PG_* 两套命名也不一致。
- 数据层症状的病因是**连接模型**（StaticPool 全进程单连接 + 未设 busy_timeout，见下方引擎创建），
  不是数据库选型。先把连接模型改对（ADR-035），而不是换数据库。

何时复审本决策 —— 满足以下任意 2 条时启动 ADR-034 复审（**复审 ≠ 迁移**）：
单库体积 > 4 GB / 稳态写 TPS > 200 / 锁等待 > 1000 次每天 / 必需跨库 JOIN > 5 个 / 需多机 HA。
2026-09-25 实测：可确认项全部未触线（最大单库 ~822 MB）。

会话管理：
- get_db() → FastAPI Depends 依赖注入
- get_sync_session() → 非请求上下文使用（如后台任务）

Phase 3 优化（2026-05）：
- 连接池健康监控（pool_size/max_overflow/pool_timeout）
- pool_pre_ping 连接验证
- pool_recycle 连接复用超时
- Prometheus 指标暴露连接池状态
"""

import logging
from contextlib import contextmanager

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import QueuePool, StaticPool

from backend.src.db.base import Base
from backend.src.shared.core.config import settings
from backend.src.shared.core.db_conn_mode import STATIC, THREADED, resolve

logger = logging.getLogger(__name__)

# ━━━ 数据库 URL ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 统一从 config.py settings 获取，禁止直接 os.environ.get()
DATABASE_URL = settings.SYNC_DATABASE_URL

# ━━━ 连接池配置 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
_is_sqlite = DATABASE_URL.startswith("sqlite")
_is_postgres = DATABASE_URL.startswith("postgresql")

# 连接池参数（仅 PostgreSQL 路径有效）
# SQLite 走 StaticPool —— 全进程复用**一条连接**，因此并发写会互相等待。
# ⚠️ 更正（2026-09-26，QA 复核 F-01）：本注释此前写"未设置 busy_timeout，SQLite 默认 5s 后即抛"，
# 与事实不符 —— 下方 `_set_sqlite_pragma` 对本引擎的连接设了 busy_timeout=30000，
# 所以**本引擎路径**的症状是最长 30 秒的等待，不是 5 秒即抛。
# 真正"无 busy_timeout（默认 0）"的是那 231 处裸 `sqlite3.connect` 调用点。
# 这正是 ADR-035（per-thread 读连接 + 全局单写者 + 统一 PRAGMA）要解决的问题，改动见任务 D01-D04。
# D01 已落地**回滚开关** `DB_CONN_MODE`（默认 `static` = 现状、零行为变化，见 db_conn_mode.py）；
# 真正改连接模型的是 D03/D04，届时在下方按 _conn_mode 分叉即可。
# 统一从 settings 读取
_pool_size = settings.DATABASE_POOL_SIZE
_max_overflow = settings.DATABASE_MAX_OVERFLOW
_pool_timeout = settings.DATABASE_POOL_TIMEOUT  # 等待连接超时（秒）
_pool_recycle = settings.DATABASE_POOL_RECYCLE  # 连接复用超时（秒）


# ━━━ 引擎创建 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
_connect_args: dict = {}
_pool_class = QueuePool  # 默认连接池

# ── 连接模型开关（D01 造壳 / ADR-035）────────────────────────────────────────
# 目的只有一个：让 D03/D04（per-thread 读连接 + 全局单写者）出问题时的回滚，
# 从「跨多文件 revert（天级）」变成「`DB_CONN_MODE=static` 重启（分钟级）」。
# 本项目**没有 git 远端**，没有「回滚到上一个发布 tag」这条路，所以这个开关比常规项目更值钱。
#
# resolve() 在**启动期读一次并冻结**（MUST-05：不得每请求重读 —— 运行中被改的 env
# 会让"我到底跑在哪个模式"变成薛定谔）。
# 非法取值 / `threaded` 未实现 → **响亮降级**（ERROR 日志 + 指标 + /health 可见），
# **不中止启动**：与 STRICT_BOOT / EVENTBUS_STRICT 的成例一致 —— 本机没有 CI 也没有远端，
# 一个 .env 拼错就让服务起不来，代价远大于收益。关键是**不静默**（见 db_conn_mode.py）。
_conn_mode = resolve()

if _is_sqlite and _conn_mode not in (STATIC, THREADED):
    # 只有 static / threaded 已实现（见 db_conn_mode.IMPLEMENTED_MODES）。走到这里 = 有人把新模式
    # 标成「已实现」却没在本文件加分支 —— 这是**代码**不一致（不是配置错），
    # 宁可响亮失败，也不要静默用错连接模型（那是数据损坏级别的错误）。
    raise RuntimeError(
        f"连接模式 {_conn_mode!r} 已标记为实现，但 {__name__} 尚未实现对应分支；"
        "请在此处按 _conn_mode 分支建引擎，或把它从 IMPLEMENTED_MODES 移回未实现列表。"
    )

if _is_sqlite:
    # 连接模型（D01/D03/D04，ADR-035）：
    #   static   → StaticPool（现状：全进程一条连接，下面这几行）。
    #   threaded → ORM 引擎**同样用 StaticPool**（单事件循环 asyncio 下 ORM 仍是单连接，
    #              本来就该是单连接）；per-thread 读连接 + 全局单写者只作用于**裸 /
    #              仓库层连接**，由 connection_factory.connect 经 connection_router 路由。
    #              所以 threaded 模式下 ORM 路径与 static 完全一致，无需分叉。
    _connect_args["check_same_thread"] = False
    _pool_class = StaticPool  # SQLite 单连接复用（替代 NullPool 的每次新建）
    if _conn_mode == THREADED:
        logger.info(
            "[SyncDB] Using SQLite with StaticPool；raw/repository 连接走 D03/D04 路由器（DB_CONN_MODE=threaded）"
        )
    else:
        logger.info("[SyncDB] Using SQLite with StaticPool（DB_CONN_MODE=%s）", _conn_mode)
    engine = create_engine(
        DATABASE_URL,
        connect_args=_connect_args,
        echo=settings.DEBUG,
        poolclass=_pool_class,
        pool_pre_ping=True,
    )
elif _is_postgres:
    logger.info(
        f"[SyncDB] PostgreSQL pool: size={_pool_size}, overflow={_max_overflow}, "
        f"timeout={_pool_timeout}s, recycle={_pool_recycle}s"
    )
    engine = create_engine(
        DATABASE_URL,
        connect_args=_connect_args,
        echo=settings.DEBUG,
        poolclass=QueuePool,
        pool_pre_ping=True,
        pool_size=_pool_size,
        max_overflow=_max_overflow,
        pool_timeout=_pool_timeout,
        pool_recycle=_pool_recycle,
    )
else:
    # 其他数据库类型（MySQL 等）
    engine = create_engine(
        DATABASE_URL,
        connect_args=_connect_args,
        echo=settings.DEBUG,
        pool_pre_ping=True,
    )


# ━━━ SQLite 优化 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
if _is_sqlite:

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_conn, connection_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=30000")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA cache_size=-64000")  # 64MB 缓存
        cursor.close()


# ━━━ 会话工厂 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


# ━━━ FastAPI 依赖注入 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
def get_db() -> Session:
    """FastAPI Depends 用：每个请求一个独立 Session。"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ━━━ 非请求上下文会话 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@contextmanager
def get_sync_session():
    """后台任务 / 非 HTTP 上下文使用。"""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception as _exc:
        # 2026-12-30：隔离环境 / 首次部署时目标表可能尚未由迁移建出
        # （实测 `no such table: sktime_model_records`）。这属于**可预期的降级**
        # （调用方已有空缓存兜底），用 ERROR 级日志会让「装配正常」被误读成故障，
        # 故降为 WARNING 并保留异常类型便于定位。
        logger.warning("Suppressed error in engine (%s): %s", type(_exc).__name__, _exc)
        db.rollback()
        raise
    finally:
        db.close()


# ━━━ 连接池状态 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def get_pool_stats() -> dict:
    """
    获取连接池统计信息（Prometheus 指标数据格式）

    Returns:
        连接池状态字典（SQLite NullPool 返回简化信息）
    """
    pool = engine.pool
    if hasattr(pool, "size") and callable(pool.size):
        # QueuePool (PostgreSQL)
        return {
            "pool_type": "QueuePool",
            "pool_size": pool.size(),
            "checked_in": pool.checkedin(),
            "checked_out": pool.checkedout(),
            "overflow": pool.overflow(),
            "timeout": _pool_timeout,
            "recycle": _pool_recycle,
        }
    # StaticPool (SQLite)
    return {
        "pool_type": "StaticPool",
        "note": "SQLite 使用 StaticPool，单连接复用",
    }


# ━━━ 初始化 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _ensure_missing_columns() -> None:
    """检查已有表是否缺少 ORM model 中定义的列，自动 ALTER TABLE 补齐。"""
    from sqlalchemy import inspect as sa_inspect

    # noqa: F811 - Base 用于元数据检查，非循环导入
    from backend.src.db.base import Base  # noqa: F811

    insp = sa_inspect(engine)
    for table_cls in Base.metadata.sorted_tables:
        tbl_name = table_cls.name
        if tbl_name not in insp.get_table_names():
            continue
        existing = {c["name"] for c in insp.get_columns(tbl_name)}
        for col in table_cls.columns:
            if col.name not in existing:
                col_type = col.type.compile(engine.dialect)
                nullable = "" if col.nullable else " NOT NULL"
                default = ""
                if col.server_default is not None:
                    default = f" DEFAULT {col.server_default.arg}"
                elif col.default is not None:
                    # Python-side default（如 Column(Integer, default=0)）
                    val = col.default.arg
                    if callable(val):
                        val = val({})  # 执行 callable default
                    if isinstance(val, str):
                        default = f" DEFAULT '{val}'"
                    elif isinstance(val, bool):
                        default = f" DEFAULT {1 if val else 0}"
                    elif val is not None:
                        default = f" DEFAULT {val}"
                elif col.nullable:
                    default = " DEFAULT NULL"
                ddl = f"ALTER TABLE {tbl_name} ADD COLUMN {col.name} {col_type}{nullable}{default}"
                try:
                    with engine.begin() as conn:
                        conn.execute(text(ddl))
                    logger.info("[DB] 补齐列: %s.%s (%s)", tbl_name, col.name, col_type)
                except Exception as _exc:
                    logger.debug("[DB] 补齐列跳过（可能已存在）: %s.%s", tbl_name, col.name)


def _ensure_missing_indexes() -> None:
    """检查已有表是否缺少 ORM model 中定义的索引，自动补齐（含唯一索引）。

    create_all 只为新表建索引；对已存在的表新增索引（如幂等唯一索引）需要此步。
    """
    from sqlalchemy import inspect as sa_inspect

    from backend.src.db.base import Base  # noqa: F811

    insp = sa_inspect(engine)
    for table_cls in Base.metadata.sorted_tables:
        tbl_name = table_cls.name
        if tbl_name not in insp.get_table_names():
            continue
        existing_idx = {i["name"] for i in insp.get_indexes(tbl_name)}
        existing_idx.update(c["name"] for c in insp.get_unique_constraints(tbl_name) if c.get("name"))
        for idx in table_cls.indexes:
            if idx.name and idx.name not in existing_idx:
                try:
                    idx.create(engine)
                    logger.info("[DB] 补齐索引: %s (%s)", idx.name, tbl_name)
                except Exception as _exc:
                    logger.debug("[DB] 补齐索引跳过: %s (%s)", idx.name, tbl_name)


def init_db() -> None:
    """创建所有表（幂等），main.py lifespan 中调用。

    注意：调用前需先 import backend.src.db（会自动加载所有 models 到 Base.metadata）。
    """
    settings.ensure_db_dir()
    Base.metadata.create_all(bind=engine)
    _ensure_missing_columns()
    _ensure_missing_indexes()
    logger.info("[DB] SQLAlchemy 表初始化完成: %s", DATABASE_URL)
