"""IAM 身份认证领域 - 实体测试"""

import unittest

from backend.src.apps.iam.domain.entities import Permission, Role, User


class TestUser(unittest.TestCase):
    """用户实体测试"""

    def test_create_user(self):
        """测试创建用户"""
        user = User(
            username="testuser",
            email="test@example.com",
        )
        self.assertEqual(user.username, "testuser")
        self.assertEqual(user.email, "test@example.com")
        self.assertTrue(user.is_active)
        self.assertFalse(user.is_superuser)
        self.assertEqual(user.roles, [])

    def test_set_and_verify_password(self):
        """测试设置和验证密码"""
        user = User(username="test", email="test@example.com")
        password = "securepassword123"

        user.set_password(password)

        # 正确密码验证成功
        self.assertTrue(user.verify_password(password))

        # 错误密码验证失败
        self.assertFalse(user.verify_password("wrongpassword"))

        # 未设置密码时验证失败
        user2 = User(username="test2", email="test2@example.com")
        self.assertFalse(user2.verify_password(password))

    def test_assign_and_remove_role(self):
        """测试分配和移除角色"""
        user = User(username="test", email="test@example.com")

        # 分配角色
        user.assign_role("role_admin")
        self.assertIn("role_admin", user.roles)

        # 重复分配不重复
        user.assign_role("role_admin")
        self.assertEqual(user.roles.count("role_admin"), 1)

        # 移除角色
        user.remove_role("role_admin")
        self.assertNotIn("role_admin", user.roles)

    def test_has_role(self):
        """测试检查角色"""
        user = User(username="test", email="test@example.com", roles=["role1", "role2"])

        self.assertTrue(user.has_role("role1"))
        self.assertTrue(user.has_role("role2"))
        self.assertFalse(user.has_role("role3"))

    def test_has_any_role(self):
        """测试检查任意角色"""
        user = User(username="test", email="test@example.com", roles=["role1", "role2"])

        self.assertTrue(user.has_any_role(["role1", "role3"]))
        self.assertTrue(user.has_any_role(["role3", "role2"]))
        self.assertFalse(user.has_any_role(["role3", "role4"]))

    def test_activate_deactivate(self):
        """测试激活和停用"""
        user = User(username="test", email="test@example.com", is_active=True)

        user.deactivate()
        self.assertFalse(user.is_active)

        user.activate()
        self.assertTrue(user.is_active)

    def test_update_last_login(self):
        """测试更新最后登录时间"""
        user = User(username="test", email="test@example.com")
        self.assertIsNone(user.last_login)

        user.update_last_login()
        self.assertIsNotNone(user.last_login)

    def test_to_dict(self):
        """测试转换为字典"""
        user = User(
            id="user-123",
            username="testuser",
            email="test@example.com",
            roles=["admin", "user"],
        )
        result = user.to_dict()

        self.assertEqual(result["id"], "user-123")
        self.assertEqual(result["username"], "testuser")
        self.assertEqual(result["email"], "test@example.com")
        self.assertEqual(result["roles"], ["admin", "user"])
        self.assertTrue(result["isActive"])
        self.assertFalse(result["isSuperuser"])


class TestRole(unittest.TestCase):
    """角色实体测试"""

    def test_create_role(self):
        """测试创建角色"""
        role = Role(
            name="管理员",
            code="admin",
            description="系统管理员",
        )
        self.assertEqual(role.name, "管理员")
        self.assertEqual(role.code, "admin")
        self.assertEqual(role.description, "系统管理员")
        self.assertFalse(role.is_system)
        self.assertEqual(role.permissions, [])

    def test_assign_and_remove_permission(self):
        """测试分配和移除权限"""
        role = Role(name="测试角色", code="test_role")

        # 分配权限
        role.assign_permission("perm_read")
        self.assertIn("perm_read", role.permissions)

        # 重复分配不重复
        role.assign_permission("perm_read")
        self.assertEqual(role.permissions.count("perm_read"), 1)

        # 移除权限
        role.remove_permission("perm_read")
        self.assertNotIn("perm_read", role.permissions)

    def test_has_permission(self):
        """测试检查权限"""
        role = Role(
            name="测试角色",
            code="test_role",
            permissions=["perm_read", "perm_write"],
        )

        self.assertTrue(role.has_permission("perm_read"))
        self.assertTrue(role.has_permission("perm_write"))
        self.assertFalse(role.has_permission("perm_delete"))

    def test_to_dict(self):
        """测试转换为字典"""
        role = Role(
            id="role-123",
            name="管理员",
            code="admin",
            description="系统管理员",
            permissions=["perm1", "perm2"],
        )
        result = role.to_dict()

        self.assertEqual(result["id"], "role-123")
        self.assertEqual(result["name"], "管理员")
        self.assertEqual(result["code"], "admin")
        self.assertEqual(result["permissions"], ["perm1", "perm2"])


class TestPermission(unittest.TestCase):
    """权限实体测试"""

    def test_create_permission(self):
        """测试创建权限"""
        permission = Permission(
            name="读取用户",
            code="user:read",
            resource="user",
            action="read",
        )
        self.assertEqual(permission.name, "读取用户")
        self.assertEqual(permission.code, "user:read")
        self.assertEqual(permission.resource, "user")
        self.assertEqual(permission.action, "read")
        self.assertEqual(permission.scope, "own")
        self.assertFalse(permission.is_system)

    def test_matches(self):
        """测试权限匹配"""
        permission = Permission(
            name="读取用户",
            code="user:read",
            resource="user",
            action="read",
        )

        self.assertTrue(permission.matches("user", "read"))
        self.assertFalse(permission.matches("user", "write"))
        self.assertFalse(permission.matches("role", "read"))

    def test_to_dict(self):
        """测试转换为字典"""
        permission = Permission(
            id="perm-123",
            name="读取用户",
            code="user:read",
            description="读取用户信息",
            resource="user",
            action="read",
            scope="all",
        )
        result = permission.to_dict()

        self.assertEqual(result["id"], "perm-123")
        self.assertEqual(result["name"], "读取用户")
        self.assertEqual(result["code"], "user:read")
        self.assertEqual(result["resource"], "user")
        self.assertEqual(result["action"], "read")
        self.assertEqual(result["scope"], "all")


if __name__ == "__main__":
    unittest.main()
