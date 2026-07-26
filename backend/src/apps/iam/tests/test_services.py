"""IAM 身份认证领域 - 服务测试"""

import unittest
from datetime import timedelta
from unittest.mock import MagicMock

from backend.src.apps.iam.domain.entities import Permission, Role, User
from backend.src.apps.iam.domain.services import AuthService, PermissionService


class TestAuthService(unittest.TestCase):
    """认证服务测试"""

    def setUp(self):
        """设置测试数据"""
        self.user = User(
            id="user-123",
            username="testuser",
            email="test@example.com",
            roles=["role_admin"],
        )
        self.user.set_password("password123")

    def test_authenticate_success(self):
        """测试认证成功"""
        result = AuthService.authenticate(self.user, "password123")
        self.assertTrue(result)

    def test_authenticate_wrong_password(self):
        """测试密码错误"""
        result = AuthService.authenticate(self.user, "wrongpassword")
        self.assertFalse(result)

    def test_authenticate_inactive_user(self):
        """测试停用用户认证失败"""
        self.user.deactivate()
        result = AuthService.authenticate(self.user, "password123")
        self.assertFalse(result)

    def test_generate_token(self):
        """测试生成令牌"""
        token = AuthService.generate_token(self.user)

        self.assertIsNotNone(token)
        self.assertIsInstance(token, str)
        self.assertTrue(len(token) > 0)

    def test_generate_token_with_custom_expiry(self):
        """测试生成带自定义过期时间的令牌"""
        token = AuthService.generate_token(self.user, expires_delta=timedelta(hours=48))
        self.assertIsNotNone(token)

    def test_validate_token_success(self):
        """测试验证令牌成功"""
        token = AuthService.generate_token(self.user)
        payload = AuthService.validate_token(token)

        self.assertIsNotNone(payload)
        self.assertEqual(payload["sub"], self.user.id)
        self.assertEqual(payload["username"], self.user.username)

    def test_validate_token_invalid(self):
        """测试无效令牌"""
        payload = AuthService.validate_token("invalid-token")
        self.assertIsNone(payload)

    def test_validate_token_empty(self):
        """测试空令牌"""
        payload = AuthService.validate_token("")
        self.assertIsNone(payload)

    def test_get_user_permissions(self):
        """测试获取用户权限"""
        # 创建模拟的仓储
        role_repo = MagicMock()
        permission_repo = MagicMock()

        role = Role(
            id="role_admin",
            name="管理员",
            code="admin",
            permissions=["perm_read", "perm_write"],
        )
        role_repo.get_by_id.return_value = role

        permission1 = Permission(id="perm_read", name="读取", code="user:read")
        permission2 = Permission(id="perm_write", name="写入", code="user:write")
        permission_repo.get_by_id.side_effect = lambda pid: {
            "perm_read": permission1,
            "perm_write": permission2,
        }.get(pid)

        # 用户分配了角色
        self.user.roles = ["role_admin"]

        permissions = AuthService.get_user_permissions(self.user, role_repo, permission_repo)

        self.assertEqual(len(permissions), 2)
        self.assertIn("user:read", permissions)
        self.assertIn("user:write", permissions)


class TestPermissionService(unittest.TestCase):
    """权限服务测试"""

    def setUp(self):
        """设置测试数据"""
        self.user = User(
            id="user-123",
            username="testuser",
            email="test@example.com",
            roles=["role_admin"],
        )

        self.role_repo = MagicMock()
        self.permission_repo = MagicMock()

        # 设置角色
        role = Role(
            id="role_admin",
            name="管理员",
            code="admin",
            permissions=["perm_read", "perm_write"],
        )
        self.role_repo.get_by_id.return_value = role

        # 设置权限
        perm_read = Permission(id="perm_read", name="读取", code="user:read")
        perm_write = Permission(id="perm_write", name="写入", code="user:write")
        self.permission_repo.get_by_id.side_effect = lambda pid: {
            "perm_read": perm_read,
            "perm_write": perm_write,
        }.get(pid)

    def test_has_permission_success(self):
        """测试有权限"""
        result = PermissionService.has_permission(self.user, "user:read", self.role_repo, self.permission_repo)
        self.assertTrue(result)

    def test_has_permission_not_found(self):
        """测试无权限"""
        result = PermissionService.has_permission(self.user, "user:delete", self.role_repo, self.permission_repo)
        self.assertFalse(result)

    def test_has_permission_inactive_user(self):
        """测试停用用户无权限"""
        self.user.deactivate()
        result = PermissionService.has_permission(self.user, "user:read", self.role_repo, self.permission_repo)
        self.assertFalse(result)

    def test_has_permission_superuser(self):
        """测试超级用户有所有权限"""
        self.user.is_superuser = True
        result = PermissionService.has_permission(self.user, "any:permission", self.role_repo, self.permission_repo)
        self.assertTrue(result)

    def test_has_any_permission_success(self):
        """测试拥有任意一个权限"""
        result = PermissionService.has_any_permission(
            self.user,
            ["user:read", "user:delete"],
            self.role_repo,
            self.permission_repo,
        )
        self.assertTrue(result)

    def test_has_any_permission_all_missing(self):
        """测试没有任意一个权限"""
        result = PermissionService.has_any_permission(
            self.user,
            ["user:delete", "user:create"],
            self.role_repo,
            self.permission_repo,
        )
        self.assertFalse(result)

    def test_has_all_permissions_success(self):
        """测试拥有所有权限"""
        result = PermissionService.has_all_permissions(
            self.user,
            ["user:read", "user:write"],
            self.role_repo,
            self.permission_repo,
        )
        self.assertTrue(result)

    def test_has_all_permissions_partial(self):
        """测试部分权限"""
        result = PermissionService.has_all_permissions(
            self.user,
            ["user:read", "user:write", "user:delete"],
            self.role_repo,
            self.permission_repo,
        )
        self.assertFalse(result)

    def test_can_access_resource_owner(self):
        """测试资源所有者可以访问"""
        result = PermissionService.can_access_resource(
            self.user,
            resource_owner_id="user-123",
            required_permission="user:read",
            role_repo=self.role_repo,
            permission_repo=self.permission_repo,
        )
        self.assertTrue(result)

    def test_can_access_resource_superuser(self):
        """测试超级用户可以访问任何资源"""
        self.user.is_superuser = True
        result = PermissionService.can_access_resource(
            self.user,
            resource_owner_id="other-user",
            required_permission="user:read",
            role_repo=self.role_repo,
            permission_repo=self.permission_repo,
        )
        self.assertTrue(result)

    def test_can_access_resource_with_permission(self):
        """测试有权限时可以访问其他用户的资源"""
        result = PermissionService.can_access_resource(
            self.user,
            resource_owner_id="other-user",
            required_permission="user:read",
            role_repo=self.role_repo,
            permission_repo=self.permission_repo,
        )
        self.assertTrue(result)


if __name__ == "__main__":
    unittest.main()
