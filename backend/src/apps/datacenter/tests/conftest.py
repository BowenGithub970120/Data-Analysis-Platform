"""测试夹具 - 应用公共依赖 + C3 迁移装配。

C3 收口说明：datacenter 的内联 CREATE TABLE 已移除，schema 唯一来源是
``migrations/app/datacenter``。测试期由本 conftest 经 runner 真 apply 迁移到一个
临时 datacenter.db，并把三个仓储类的 ``_DB_DIR`` 重定向到该库，保证 API/集成测试
拿到与线上一致的 schema（且隔离、可恢复，不污染真实数据目录）。
"""

import sys

import pytest

from backend.src.shared.core.paths import BACKEND_DIR

REPO_BACKEND = BACKEND_DIR
if str(REPO_BACKEND) not in sys.path:
    sys.path.insert(0, str(REPO_BACKEND))

from backend.src.db.migrations.runner import (  # noqa: E402
    apply_db,
    db_key_to_path,
    discover,
    plan_db,
)

DATA_CENTER_DB_KEY = "app/datacenter"
MIGRATIONS_ROOT = REPO_BACKEND / "src" / "db" / "migrations"


@pytest.fixture(scope="session", autouse=True)
def _datacenter_migration_applied(tmp_path_factory):
    """C3：datacenter 内联 DDL 已收口，测试期由 migration 提供 schema。

    用 runner 真实 apply ``migrations/app/datacenter`` 到临时库，
    并让三个仓储类指向该库。
    """
    from backend.src.apps.datacenter.infrastructure.repositories import (  # noqa: E402
        SQLiteDataSourceRepository,
        SQLiteDataSyncTaskRepository,
        SQLiteDataTableRepository,
    )

    tmp = tmp_path_factory.mktemp("datacenter_db")
    db_path = db_key_to_path(DATA_CENTER_DB_KEY, data_dir=tmp)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if not db_path.exists():
        db_path.touch()  # runner 不自动建库，先放一个空文件

    discovery = discover(MIGRATIONS_ROOT)
    assert DATA_CENTER_DB_KEY in discovery.migrations, "datacenter 迁移缺失"
    plan = plan_db(
        DATA_CENTER_DB_KEY,
        discovery.migrations[DATA_CENTER_DB_KEY],
        data_dir=tmp,
    )
    assert not plan.issues, f"datacenter 迁移计划有问题：{plan.issues}"
    apply_db(plan, apply=True, applied_by="test")

    # 仓储连接路径为 settings.DB_DIR / "datacenter.db"，而 settings.DB_DIR == <root>/data/app，
    # 等价于 runner 的 db_key "app/datacenter" -> <root>/data/app/datacenter.db。
    # 故此处 _DB_DIR 指向 tmp/app 以对齐迁移实际落库位置。
    app_dir = tmp / "app"
    app_dir.mkdir(parents=True, exist_ok=True)
    for cls in (
        SQLiteDataSourceRepository,
        SQLiteDataTableRepository,
        SQLiteDataSyncTaskRepository,
    ):
        cls._DB_DIR = app_dir

    yield


@pytest.fixture
def mock_session():
    """Mock SQLAlchemy session"""
    from unittest.mock import MagicMock

    return MagicMock()


@pytest.fixture
def mock_db(mock_session):
    """Mock database dependency"""
    yield mock_session
