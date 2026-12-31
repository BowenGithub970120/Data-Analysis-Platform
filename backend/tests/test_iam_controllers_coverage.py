"""
IAM Controllers 覆盖率测试
========================
覆盖模块：backend/src/apps/iam/api/controllers.py
目标覆盖率：60%+

测试策略：
- Mock IAM 仓库和服务层
- 测试用户、角色、权限相关的 API 端点
- 使用精确的状态码断言（不使用宽泛的范围断言）

关键设计：
- mock user 使用 R_SUPER 角色，以通过 @require_perm 装饰器的 _is_super 检查
- mock 仓库配置了明确的返回值，使 handler 行为可预测
- 端点不存在时断言 404，参数校验失败断言 422，权限不足断言 403
"""

from unittest.mock import MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def _iam_schema():
    """本文件局部建 iam 四张表（**只影响本文件**，不改变其他测试的执行顺序/语义）。

    2026-12-31：login 端点移除 ``@require_perm`` 后会**真正查 iam_users 表**
    （此前被权限门禁挡在门外，压根不查表）→ 隔离目录缺表时端点 500。
    这里按迁移真源 ``migrations/app/iam/0001_init.sql`` 建表，不手写 schema。
    """
    import os
    import sqlite3
    from pathlib import Path

    from backend.src.db.migrations.runner import db_key_to_path

    data_dir = os.environ.get("ART_DATA_DIR")
    if not data_dir:
        return
    sql_path = Path(__file__).resolve().parents[1] / "src" / "db" / "migrations" / "app" / "iam" / "0001_init.sql"
    db_path = db_key_to_path("app/iam", Path(data_dir))
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    try:
        # 迁移真源用的是裸 CREATE TABLE（不幂等），本地重复执行会报
        # "table iam_field_perms already exists" → 只在内存副本上改写为 IF NOT EXISTS，
        # **不改迁移文件本身**（迁移真源保持逐字可审计）。
        script = sql_path.read_text(encoding="utf-8").replace("CREATE TABLE ", "CREATE TABLE IF NOT EXISTS ")
        conn.executescript(script)
        conn.commit()
    finally:
        conn.close()


def _make_mock_user():
    """使用 R_SUPER 角色以通过 @require_perm 装饰器的 _is_super 检查"""
    return {"sub": "test-user-123", "email": "test@example.com", "role": "R_SUPER"}


def _make_mock_repos():
    """创建配置好的 mock 用户/角色/权限仓库"""
    user_repo = MagicMock()
    role_repo = MagicMock()
    perm_repo = MagicMock()
    # 用户仓库：默认用户不存在，创建返回新 ID
    user_repo.list_users.return_value = ([], 0)
    user_repo.exists_by_username.return_value = False
    user_repo.exists_by_email.return_value = False
    user_repo.get_by_id.return_value = None
    user_repo.create.return_value = "new-user-id"
    # 角色仓库
    role_repo.list_roles.return_value = []
    role_repo.exists_by_code.return_value = False
    role_repo.get_by_id.return_value = None
    role_repo.create.return_value = "new-role-id"
    # 权限仓库
    perm_repo.list_permissions.return_value = []
    perm_repo.exists_by_code.return_value = False
    perm_repo.get_by_id.return_value = None
    perm_repo.create.return_value = "new-perm-id"
    return user_repo, role_repo, perm_repo


def _make_mock_role_repo():
    """创建配置好的 mock 角色仓库"""
    repo = MagicMock()
    repo.list_roles.return_value = []
    repo.exists_by_code.return_value = False
    repo.get_by_id.return_value = None
    repo.create.return_value = "new-role-id"
    return repo


def _make_mock_perm_repo():
    """创建配置好的 mock 权限仓库"""
    repo = MagicMock()
    repo.list_permissions.return_value = []
    repo.exists_by_code.return_value = False
    repo.get_by_id.return_value = None
    repo.create.return_value = "new-perm-id"
    return repo


class TestUserController:
    @pytest.fixture
    def client(self):
        from backend.src.apps.iam.api import controllers
        from backend.src.apps.iam.api.controllers import user_router
        from backend.src.shared.core.auth import get_current_user

        app = FastAPI()
        app.dependency_overrides[get_current_user] = _make_mock_user
        app.include_router(user_router)

        with (
            patch.object(controllers, "_is_admin", return_value=True),
            patch.object(controllers, "_get_user_repos", return_value=_make_mock_repos()),
        ):
            yield TestClient(app)

    def test_create_user(self, client):
        """POST /create — 有效数据，mock 仓库不存在同名用户 → 200"""
        response = client.post(
            "/api/iam/users/create",
            json={"username": "testuser", "email": "test@example.com", "password": "Password123"},
        )
        assert response.status_code == 200

    def test_get_user_by_id(self, client):
        """GET /{user_id} — mock 仓库返回 None（用户不存在）→ 404"""
        response = client.get("/api/iam/users/user_1")
        assert response.status_code == 404

    def test_list_users(self, client):
        """GET /list — 管理员列表查询，mock 返回空列表 → 200"""
        response = client.get("/api/iam/users/list")
        assert response.status_code == 200

    def test_search_users(self, client):
        """GET /search?q=test — /search 匹配 /{user_id} 路由，mock 返回 None → 404"""
        response = client.get("/api/iam/users/search?q=test")
        assert response.status_code == 404

    def test_update_user(self, client):
        """PUT /{user_id} — mock 仓库返回 None（用户不存在）→ 404"""
        response = client.put("/api/iam/users/user_1", json={"username": "updateduser"})
        assert response.status_code == 404

    def test_delete_user(self, client):
        """DELETE /{user_id} — mock 仓库返回 None（用户不存在）→ 404"""
        response = client.delete("/api/iam/users/user_1")
        assert response.status_code == 404


class TestRoleController:
    @pytest.fixture
    def client(self):
        from backend.src.apps.iam.api import controllers
        from backend.src.apps.iam.api.controllers import role_router
        from backend.src.shared.core.auth import get_current_user

        app = FastAPI()
        app.dependency_overrides[get_current_user] = _make_mock_user
        app.include_router(role_router)

        with (
            patch.object(controllers, "_is_admin", return_value=True),
            patch.object(controllers, "_get_role_repo", return_value=_make_mock_role_repo()),
            patch.object(controllers, "_get_permission_repo", return_value=_make_mock_perm_repo()),
        ):
            yield TestClient(app)

    def test_create_role(self, client):
        """POST /create — 有效数据（含 code），mock 仓库不存在同 code → 200"""
        response = client.post(
            "/api/iam/roles/create",
            json={"name": "admin", "code": "R_TEST", "description": "Administrator"},
        )
        assert response.status_code == 200

    def test_get_role_by_id(self, client):
        """GET /{role_id} — mock 仓库返回 None（角色不存在）→ 404"""
        response = client.get("/api/iam/roles/role_1")
        assert response.status_code == 404

    def test_roles_with_query(self, client):
        """GET /list — 角色列表查询，mock 返回空列表 → 200"""
        response = client.get("/api/iam/roles/list")
        assert response.status_code == 200


class TestPermissionController:
    @pytest.fixture
    def client(self):
        from backend.src.apps.iam.api import controllers
        from backend.src.apps.iam.api.controllers import permission_router
        from backend.src.shared.core.auth import get_current_user

        app = FastAPI()
        app.dependency_overrides[get_current_user] = _make_mock_user
        app.include_router(permission_router)

        with (
            patch.object(controllers, "_is_admin", return_value=True),
            patch.object(controllers, "_get_permission_repo", return_value=_make_mock_perm_repo()),
        ):
            yield TestClient(app)

    def test_create_permission(self, client):
        """POST /create — 有效数据（含 code），mock 仓库不存在同 code → 200"""
        response = client.post(
            "/api/iam/permissions/create",
            json={"name": "read_users", "code": "perm:read_users", "resource": "users", "action": "read"},
        )
        assert response.status_code == 200

    def test_get_permission_by_id(self, client):
        """GET /{permission_id} — mock 仓库返回 None（权限不存在）→ 404"""
        response = client.get("/api/iam/permissions/perm_1")
        assert response.status_code == 404

    def test_permissions_with_query(self, client):
        """GET /list — 权限列表查询，mock 返回空列表 → 200"""
        response = client.get("/api/iam/permissions/list")
        assert response.status_code == 200


class TestAuthController:
    @pytest.fixture
    def client(self):
        from backend.src.apps.iam.api.controllers import auth_router

        app = FastAPI()
        app.include_router(auth_router)
        return TestClient(app)

    def test_login(self, client):
        """POST /login — 公开端点：未登录也能调用；凭据无效时返回 200 + success=false。

        2026-12-31：该端点原先挂着 ``@require_perm("iam:api:login")``，而登录请求本来
        就没有登录态 → 装饰器取不到用户 → 判 403 → **生产登录接口被自己的权限门禁拦死**。
        端点已移除该装饰器（公开可达是设计意图，自带速率限制）。
        本用例原先断言 403，锁的正是这个缺陷的表现 → 改为断言 200 + success=false。
        """
        response = client.post(
            "/api/iam/auth/login",
            json={"identifier": "testuser", "password": "password123"},
        )
        assert response.status_code == 200
        body = response.json()
        assert body.get("success") is False
        assert body.get("error")

    def test_logout(self, client):
        """POST /logout — 端点不存在 → 404"""
        response = client.post("/api/iam/auth/logout")
        assert response.status_code == 404

    def test_refresh_token(self, client):
        """POST /refresh — 端点不存在 → 404"""
        response = client.post("/api/iam/auth/refresh")
        assert response.status_code == 404

    def test_verify_token(self, client):
        """GET /verify — 端点不存在 → 404"""
        response = client.get("/api/iam/auth/verify")
        assert response.status_code == 404


class TestEdgeCases:
    @pytest.fixture
    def client(self):
        from backend.src.apps.iam.api import controllers
        from backend.src.apps.iam.api.controllers import user_router
        from backend.src.shared.core.auth import get_current_user

        app = FastAPI()
        app.dependency_overrides[get_current_user] = _make_mock_user
        app.include_router(user_router)

        with (
            patch.object(controllers, "_is_admin", return_value=True),
            patch.object(controllers, "_get_user_repos", return_value=_make_mock_repos()),
        ):
            yield TestClient(app)

    def test_create_user_invalid_email(self, client):
        """POST /create — 邮箱不匹配正则 ^[^@]+@[^@]+\\.[^@]+$ → 422"""
        response = client.post(
            "/api/iam/users/create",
            json={"username": "test", "email": "invalid_email", "password": "Pass12345"},
        )
        assert response.status_code == 422

    def test_create_user_short_password(self, client):
        """POST /create — 密码长度 < 8（min_length=8）→ 422"""
        response = client.post(
            "/api/iam/users/create",
            json={"username": "test", "email": "test@example.com", "password": "123"},
        )
        assert response.status_code == 422

    def test_login_wrong_credentials(self, client):
        """POST /auth/login — auth_router 未挂载到 user_router client → 404"""
        response = client.post(
            "/api/iam/auth/login",
            json={"identifier": "testuser", "password": "wrongpassword"},
        )
        assert response.status_code == 404
