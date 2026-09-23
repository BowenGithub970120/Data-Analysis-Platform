"""API Gateway IAM 集成测试

覆盖：
- 超级用户访问受限资源 → 200
- 普通用户访问受限资源 → 403
- 不同角色权限验证
"""

from unittest.mock import patch

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from backend.src.shared.core.auth import get_current_super_user, get_current_user

# ── 构建测试用 FastAPI 应用 ───────────────────────────────


def _create_iam_app() -> FastAPI:
    """创建带 IAM 权限控制的测试应用"""
    app = FastAPI()

    @app.get("/api/public-data")
    async def public_route(user: dict = Depends(get_current_user)):
        """普通用户可访问"""
        return {"message": "public_ok", "user_id": user.get("sub")}

    @app.get("/api/admin/config")
    async def admin_config(user: dict = Depends(get_current_super_user)):
        """仅超级管理员可访问"""
        return {"message": "admin_config", "user_id": user.get("sub")}

    @app.post("/api/admin/users")
    async def create_user(user: dict = Depends(get_current_super_user)):
        """仅超级管理员可执行"""
        return {"message": "user_created"}

    @app.delete("/api/admin/cache")
    async def clear_cache(user: dict = Depends(get_current_super_user)):
        """仅超级管理员可执行"""
        return {"message": "cache_cleared"}

    return app


@pytest.fixture
def iam_client():
    """IAM 测试客户端"""
    app = _create_iam_app()
    return TestClient(app)


# ── Mock 用户载荷 ────────────────────────────────────────

_SUPER_USER_PAYLOAD = {
    "sub": "super-001",
    "email": "admin@example.com",
    "role": "SUPER_ADMIN",
    "app_metadata": {"role": "SUPER_ADMIN"},
}

_NORMAL_USER_PAYLOAD = {
    "sub": "user-001",
    "email": "user@example.com",
    "role": "authenticated",
    "app_metadata": {"role": "authenticated"},
}

_SERVICE_ROLE_PAYLOAD = {
    "sub": "service-001",
    "email": "service@example.com",
    "role": "SERVICE_ROLE",
    "app_metadata": {"role": "SERVICE_ROLE"},
}

_R_SUPER_PAYLOAD = {
    "sub": "rsuper-001",
    "email": "rsuper@example.com",
    "role": "R_SUPER",
    "app_metadata": {"role": "R_SUPER"},
}


# ── 超级用户访问受限资源 → 200 ───────────────────────────


class TestSuperUserAccess:
    """超级用户访问受限资源 → 200"""

    def test_super_admin_access_admin_config(self, iam_client):
        """super_admin 角色访问管理配置 → 200"""
        with (
            patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", False),
            patch("backend.src.shared.core.auth._decode_jwt_payload", return_value=_SUPER_USER_PAYLOAD),
        ):
            response = iam_client.get(
                "/api/admin/config",
                headers={"Authorization": "Bearer fake-super-token"},
            )
            assert response.status_code == 200
            assert response.json()["message"] == "admin_config"

    def test_super_admin_access_create_user(self, iam_client):
        """super_admin 角色创建用户 → 200"""
        with (
            patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", False),
            patch("backend.src.shared.core.auth._decode_jwt_payload", return_value=_SUPER_USER_PAYLOAD),
        ):
            response = iam_client.post(
                "/api/admin/users",
                headers={"Authorization": "Bearer fake-super-token"},
            )
            assert response.status_code == 200

    def test_super_admin_access_clear_cache(self, iam_client):
        """super_admin 角色清除缓存 → 200"""
        with (
            patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", False),
            patch("backend.src.shared.core.auth._decode_jwt_payload", return_value=_SUPER_USER_PAYLOAD),
        ):
            response = iam_client.delete(
                "/api/admin/cache",
                headers={"Authorization": "Bearer fake-super-token"},
            )
            assert response.status_code == 200

    def test_service_role_access_admin(self, iam_client):
        """service_role 角色访问管理接口 → 200"""
        with (
            patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", False),
            patch("backend.src.shared.core.auth._decode_jwt_payload", return_value=_SERVICE_ROLE_PAYLOAD),
        ):
            response = iam_client.get(
                "/api/admin/config",
                headers={"Authorization": "Bearer fake-service-token"},
            )
            assert response.status_code == 200

    def test_r_super_access_admin(self, iam_client):
        """r_super 角色访问管理接口 → 200"""
        with (
            patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", False),
            patch("backend.src.shared.core.auth._decode_jwt_payload", return_value=_R_SUPER_PAYLOAD),
        ):
            response = iam_client.get(
                "/api/admin/config",
                headers={"Authorization": "Bearer fake-rsuper-token"},
            )
            assert response.status_code == 200


# ── 普通用户访问受限资源 → 403 ───────────────────────────


class TestNormalUserForbidden:
    """普通用户访问受限资源 → 403"""

    def test_normal_user_admin_config_forbidden(self, iam_client):
        """普通用户访问管理配置 → 403"""
        with (
            patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", False),
            patch("backend.src.shared.core.auth._decode_jwt_payload", return_value=_NORMAL_USER_PAYLOAD),
        ):
            response = iam_client.get(
                "/api/admin/config",
                headers={"Authorization": "Bearer fake-user-token"},
            )
            assert response.status_code == 403

    def test_normal_user_create_user_forbidden(self, iam_client):
        """普通用户创建用户 → 403"""
        with (
            patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", False),
            patch("backend.src.shared.core.auth._decode_jwt_payload", return_value=_NORMAL_USER_PAYLOAD),
        ):
            response = iam_client.post(
                "/api/admin/users",
                headers={"Authorization": "Bearer fake-user-token"},
            )
            assert response.status_code == 403

    def test_normal_user_clear_cache_forbidden(self, iam_client):
        """普通用户清除缓存 → 403"""
        with (
            patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", False),
            patch("backend.src.shared.core.auth._decode_jwt_payload", return_value=_NORMAL_USER_PAYLOAD),
        ):
            response = iam_client.delete(
                "/api/admin/cache",
                headers={"Authorization": "Bearer fake-user-token"},
            )
            assert response.status_code == 403

    def test_normal_user_public_data_allowed(self, iam_client):
        """普通用户访问公开数据 → 200"""
        with (
            patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", False),
            patch("backend.src.shared.core.auth._decode_jwt_payload", return_value=_NORMAL_USER_PAYLOAD),
        ):
            response = iam_client.get(
                "/api/public-data",
                headers={"Authorization": "Bearer fake-user-token"},
            )
            assert response.status_code == 200
            assert response.json()["user_id"] == "user-001"


# ── 角色元数据变体测试 ───────────────────────────────────


class TestRoleMetadataVariants:
    """角色信息存储在不同位置（role 字段 vs app_metadata.role）"""

    def test_role_in_app_metadata(self, iam_client):
        """角色在 app_metadata 中而非 role 字段"""
        payload = {
            "sub": "meta-admin",
            "email": "admin2@example.com",
            "role": "authenticated",  # role 字段不是管理员
            "app_metadata": {"role": "SUPER_ADMIN"},  # 但 metadata 中是
        }
        with (
            patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", False),
            patch("backend.src.shared.core.auth._decode_jwt_payload", return_value=payload),
        ):
            response = iam_client.get(
                "/api/admin/config",
                headers={"Authorization": "Bearer fake-meta-admin-token"},
            )
            assert response.status_code == 200

    def test_both_role_fields_not_admin(self, iam_client):
        """role 和 app_metadata.role 都不是管理员 → 403"""
        payload = {
            "sub": "not-admin",
            "email": "notadmin@example.com",
            "role": "authenticated",
            "app_metadata": {"role": "authenticated"},
        }
        with (
            patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", False),
            patch("backend.src.shared.core.auth._decode_jwt_payload", return_value=payload),
        ):
            response = iam_client.get(
                "/api/admin/config",
                headers={"Authorization": "Bearer fake-not-admin-token"},
            )
            assert response.status_code == 403

    def test_empty_app_metadata(self, iam_client):
        """app_metadata 为空 → 403"""
        payload = {
            "sub": "empty-meta",
            "email": "empty@example.com",
            "role": "authenticated",
            "app_metadata": {},
        }
        with (
            patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", False),
            patch("backend.src.shared.core.auth._decode_jwt_payload", return_value=payload),
        ):
            response = iam_client.get(
                "/api/admin/config",
                headers={"Authorization": "Bearer fake-empty-meta-token"},
            )
            assert response.status_code == 403

    def test_no_app_metadata_key(self, iam_client):
        """无 app_metadata 键 → 403"""
        payload = {
            "sub": "no-meta",
            "email": "nometa@example.com",
            "role": "authenticated",
        }
        with (
            patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", False),
            patch("backend.src.shared.core.auth._decode_jwt_payload", return_value=payload),
        ):
            response = iam_client.get(
                "/api/admin/config",
                headers={"Authorization": "Bearer fake-no-meta-token"},
            )
            assert response.status_code == 403

    def test_case_insensitive_role(self, iam_client):
        """角色比较不区分大小写"""
        payload = {
            "sub": "upper-admin",
            "email": "upper@example.com",
            "role": "SUPER_ADMIN",
            "app_metadata": {},
        }
        with (
            patch("backend.src.shared.core.auth._SKIP_AUTH_IN_DEV", False),
            patch("backend.src.shared.core.auth._decode_jwt_payload", return_value=payload),
        ):
            response = iam_client.get(
                "/api/admin/config",
                headers={"Authorization": "Bearer fake-upper-admin-token"},
            )
            assert response.status_code == 200
