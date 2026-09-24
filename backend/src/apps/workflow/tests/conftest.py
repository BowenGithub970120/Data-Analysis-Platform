"""workflow 模块测试夹具

设置 sys.path 并提供 mock 数据库会话等公共 fixture，
遵循 backend/tests/conftest.py 的路径设置规范。
"""

import sys

from backend.src.shared.core.paths import PROJECT_ROOT

# ── 路径设置（必须在导入任何项目模块之前）────────────────────────────────────
# backend/src/apps/workflow/tests/conftest.py
# → parent = workflow → src → apps → backend → 项目根目录
_project_root = PROJECT_ROOT
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

_src_path = _project_root / "backend" / "src"
if str(_src_path) not in sys.path:
    sys.path.insert(0, str(_src_path))

from contextlib import contextmanager
from unittest.mock import MagicMock

import pytest

# ── Mock 数据库会话 ──────────────────────────────────────────────────────────


@pytest.fixture
def mock_session():
    """Mock SQLAlchemy session，用于避免真实数据库连接。"""
    return MagicMock()


@pytest.fixture
def mock_db(mock_session):
    """Mock 数据库依赖（兼容 backend/tests/conftest.py 命名）。"""
    yield mock_session


@pytest.fixture
def mock_sync_session():
    """Mock get_sync_session 上下文管理器。

    用法：
        with patch("...get_sync_session", mock_sync_session):
            ...
    """
    session = MagicMock()

    @contextmanager
    def _mock_cm():
        yield session

    _mock_cm.session = session
    return _mock_cm


# ── workflow 专用 fixture ────────────────────────────────────────────────────


@pytest.fixture
def sample_workflow_orm():
    """构造一个 mock WorkflowORM 对象。"""
    orm = MagicMock()
    orm.id = "wf-001"
    orm.user_id = "user-001"
    orm.name = "测试工作流"
    orm.description = "测试描述"
    orm.graph_json = '{"nodes": [], "edges": []}'
    orm.version = 1
    orm.is_template = 0
    orm.updated_at = "2024-01-01 00:00:00"
    orm.to_dict.return_value = {
        "id": "wf-001",
        "user_id": "user-001",
        "name": "测试工作流",
        "description": "测试描述",
        "graph_json": '{"nodes": [], "edges": []}',
        "version": 1,
        "is_template": 0,
    }
    return orm


@pytest.fixture
def sample_run_orm():
    """构造一个 mock WorkflowRunORM 对象。"""
    orm = MagicMock()
    orm.id = "run-001"
    orm.workflow_id = "wf-001"
    orm.user_id = "user-001"
    orm.status = "completed"
    orm.started_at = "2024-01-01 10:00:00"
    orm.finished_at = "2024-01-01 10:05:00"
    orm.error_msg = None
    orm.parameters_snapshot = None
    orm.to_dict.return_value = {
        "id": "run-001",
        "workflow_id": "wf-001",
        "user_id": "user-001",
        "status": "completed",
        "started_at": "2024-01-01 10:00:00",
        "finished_at": "2024-01-01 10:05:00",
        "error_msg": None,
    }
    return orm
