"""
Alembic 迁移环境配置
===================

从 backend.core.config.settings 获取数据库 URL，
自动导入所有 ORM 模型以支持 --autogenerate。
"""

import os
import sys
from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool

from alembic import context

# 确保项目根目录和 backend 在 sys.path 中
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_BACKEND_DIR = os.path.join(_PROJECT_ROOT, "backend")
for _p in (_PROJECT_ROOT, _BACKEND_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# 加载 .env 文件（与 main.py 保持一致）
try:
    from dotenv import load_dotenv

    load_dotenv(os.path.join(_PROJECT_ROOT, ".env.local"), override=True)
    load_dotenv(os.path.join(_PROJECT_ROOT, ".env"), override=False)
except ImportError:
    pass

# Alembic Config 对象
config = context.config

# 日志配置
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# ── 导入所有 ORM 模型（确保 Base.metadata 包含所有表） ────────────────────
# 导入 models 包以触发注册
import backend.db.models  # noqa: E402, F401

# ── 从配置获取数据库 URL ──────────────────────────────────────────────────
from backend.core.config import settings  # noqa: E402
from backend.db.base import Base  # noqa: E402

target_metadata = Base.metadata

# 使用同步 URL（Alembic 需要同步连接）
sync_url = settings.SYNC_DATABASE_URL
config.set_main_option("sqlalchemy.url", sync_url)


def run_migrations_offline() -> None:
    """离线模式：生成 SQL 脚本（不连接数据库）。

    用法：
        alembic upgrade head --sql > migration.sql
    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """在线模式：直接连接数据库执行迁移。

    用法：
        alembic upgrade head

    SQLite 兼容性：
        通过 ``render_as_batch=True`` 让 alembic 在 SQLite 上使用
        "create new table / copy data / drop old / rename" 模式
        实现 ALTER COLUMN 等操作（SQLite 原生不支持单列 ALTER）。
    """
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    # 仅 SQLite 启用 batch 模式；PostgreSQL 走原生 ALTER 更高效
    is_sqlite = (sync_url or "").startswith("sqlite")

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=is_sqlite,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
