"""IAM 身份认证上下文 - 命令处理器"""

from typing import TYPE_CHECKING, Any

from ..domain.entities import FieldPerm, Permission, Role, User
from ..domain.repositories import (
    FieldPermRepository,
    PermissionRepository,
    RoleRepository,
    UserRepository,
)
from .commands import (
    AssignPermissionToRoleCommand,
    AssignRoleCommand,
    BatchSaveFieldPermCommand,
    CreateFieldPermCommand,
    CreatePermissionCommand,
    CreateRoleCommand,
    CreateUserCommand,
    DeleteFieldPermCommand,
    DeleteFieldPermsByResourceCommand,
    DeletePermissionCommand,
    DeleteRoleCommand,
    DeleteUserCommand,
    RemovePermissionFromRoleCommand,
    RemoveRoleCommand,
    UpdateFieldPermCommand,
    UpdatePermissionCommand,
    UpdateRoleCommand,
    UpdateUserCommand,
)

if TYPE_CHECKING:
    pass


class UserCommandHandler:
    """用户命令处理器"""

    def __init__(
        self,
        user_repo: UserRepository,
        role_repo: RoleRepository | None = None,
    ):
        self._user_repo = user_repo
        self._role_repo = role_repo

    def handle_create(self, command: CreateUserCommand) -> dict:
        """处理创建用户"""
        # 检查用户名是否存在
        if self._user_repo.exists_by_username(command.username):
            return {"success": False, "error": "用户名已存在", "code": 400}

        # 检查邮箱是否存在
        if self._user_repo.exists_by_email(command.email):
            return {"success": False, "error": "邮箱已存在", "code": 400}

        # 创建用户
        user = User(
            username=command.username,
            email=command.email,
            roles=command.roles or [],
        )
        user.set_password(command.password)

        if command.is_active is not None:
            user.is_active = command.is_active
        if command.is_superuser is not None:
            user.is_superuser = command.is_superuser

        user_id = self._user_repo.create(user)
        return {"data": {"id": user_id}, "message": "用户创建成功", "success": True}

    def handle_update(self, command: UpdateUserCommand) -> dict:
        """处理更新用户"""
        user = self._user_repo.get_by_id(command.user_id)
        if not user:
            return {"success": False, "error": "用户不存在", "code": 404}

        data: dict[str, Any] = {}
        if command.username is not None:
            if command.username != user.username and self._user_repo.exists_by_username(command.username):
                return {"success": False, "error": "用户名已存在", "code": 400}
            data["username"] = command.username
        if command.email is not None:
            if command.email != user.email and self._user_repo.exists_by_email(command.email):
                return {"success": False, "error": "邮箱已存在", "code": 400}
            data["email"] = command.email
        if command.password is not None:
            user.set_password(command.password)
            data["password_hash"] = user.password_hash
            data["salt"] = user.salt
        if command.is_active is not None:
            data["is_active"] = command.is_active
        if command.is_superuser is not None:
            data["is_superuser"] = command.is_superuser
        if command.roles is not None:
            data["roles"] = command.roles

        self._user_repo.update(command.user_id, data)
        return {"message": "用户更新成功", "success": True}

    def handle_delete(self, command: DeleteUserCommand) -> dict:
        """处理删除用户"""
        user = self._user_repo.get_by_id(command.user_id)
        if not user:
            return {"success": False, "error": "用户不存在", "code": 404}

        # 不能删除自己
        if command.user_id == command.request_user_id:
            return {"success": False, "error": "不能删除自己", "code": 400}

        self._user_repo.delete(command.user_id)
        return {"message": "用户删除成功", "success": True}

    def handle_assign_role(self, command: AssignRoleCommand) -> dict:
        """处理分配角色"""
        user = self._user_repo.get_by_id(command.user_id)
        if not user:
            return {"success": False, "error": "用户不存在", "code": 404}

        user.assign_role(command.role_id)
        self._user_repo.update(command.user_id, {"roles": user.roles})
        return {"message": "角色分配成功", "success": True}

    def handle_remove_role(self, command: RemoveRoleCommand) -> dict:
        """处理移除角色"""
        user = self._user_repo.get_by_id(command.user_id)
        if not user:
            return {"success": False, "error": "用户不存在", "code": 404}

        user.remove_role(command.role_id)
        self._user_repo.update(command.user_id, {"roles": user.roles})
        return {"message": "角色移除成功", "success": True}


class RoleCommandHandler:
    """角色命令处理器"""

    def __init__(
        self,
        role_repo: RoleRepository,
        permission_repo: PermissionRepository | None = None,
    ):
        self._role_repo = role_repo
        self._permission_repo = permission_repo

    def handle_create(self, command: CreateRoleCommand) -> dict:
        """处理创建角色"""
        if self._role_repo.exists_by_code(command.code):
            return {"success": False, "error": "角色代码已存在", "code": 400}

        role = Role(
            name=command.name,
            code=command.code,
            description=command.description,
            permissions=command.permissions or [],
            is_system=command.is_system,
        )
        role_id = self._role_repo.create(role)
        return {"data": {"id": role_id}, "message": "角色创建成功", "success": True}

    def handle_update(self, command: UpdateRoleCommand) -> dict:
        """处理更新角色"""
        role = self._role_repo.get_by_id(command.role_id)
        if not role:
            return {"success": False, "error": "角色不存在", "code": 404}

        if role.is_system:
            return {"success": False, "error": "系统内置角色不能修改", "code": 403}

        data: dict[str, Any] = {}
        if command.name is not None:
            data["name"] = command.name
        if command.description is not None:
            data["description"] = command.description
        if command.permissions is not None:
            data["permissions"] = command.permissions

        self._role_repo.update(command.role_id, data)
        return {"message": "角色更新成功", "success": True}

    def handle_delete(self, command: DeleteRoleCommand) -> dict:
        """处理删除角色"""
        role = self._role_repo.get_by_id(command.role_id)
        if not role:
            return {"success": False, "error": "角色不存在", "code": 404}

        if role.is_system:
            return {"success": False, "error": "系统内置角色不能删除", "code": 403}

        self._role_repo.delete(command.role_id)
        return {"message": "角色删除成功", "success": True}

    def handle_assign_permission(self, command: AssignPermissionToRoleCommand) -> dict:
        """处理分配权限到角色"""
        role = self._role_repo.get_by_id(command.role_id)
        if not role:
            return {"success": False, "error": "角色不存在", "code": 404}

        role.assign_permission(command.permission_id)
        self._role_repo.update(command.role_id, {"permissions": role.permissions})
        return {"message": "权限分配成功", "success": True}

    def handle_remove_permission(self, command: RemovePermissionFromRoleCommand) -> dict:
        """处理从角色移除权限"""
        role = self._role_repo.get_by_id(command.role_id)
        if not role:
            return {"success": False, "error": "角色不存在", "code": 404}

        role.remove_permission(command.permission_id)
        self._role_repo.update(command.role_id, {"permissions": role.permissions})
        return {"message": "权限移除成功", "success": True}


class PermissionCommandHandler:
    """权限命令处理器"""

    def __init__(self, permission_repo: PermissionRepository):
        self._permission_repo = permission_repo

    def handle_create(self, command: CreatePermissionCommand) -> dict:
        """处理创建权限"""
        if self._permission_repo.exists_by_code(command.code):
            return {"success": False, "error": "权限代码已存在", "code": 400}

        permission = Permission(
            name=command.name,
            code=command.code,
            description=command.description,
            resource=command.resource,
            action=command.action,
            scope=command.scope,
            is_system=command.is_system,
        )
        permission_id = self._permission_repo.create(permission)
        return {"data": {"id": permission_id}, "message": "权限创建成功", "success": True}

    def handle_update(self, command: UpdatePermissionCommand) -> dict:
        """处理更新权限"""
        permission = self._permission_repo.get_by_id(command.permission_id)
        if not permission:
            return {"success": False, "error": "权限不存在", "code": 404}

        if permission.is_system:
            return {"success": False, "error": "系统内置权限不能修改", "code": 403}

        data: dict[str, Any] = {}
        if command.name is not None:
            data["name"] = command.name
        if command.description is not None:
            data["description"] = command.description
        if command.scope is not None:
            data["scope"] = command.scope

        self._permission_repo.update(command.permission_id, data)
        return {"message": "权限更新成功", "success": True}

    def handle_delete(self, command: DeletePermissionCommand) -> dict:
        """处理删除权限"""
        permission = self._permission_repo.get_by_id(command.permission_id)
        if not permission:
            return {"success": False, "error": "权限不存在", "code": 404}

        if permission.is_system:
            return {"success": False, "error": "系统内置权限不能删除", "code": 403}

        self._permission_repo.delete(command.permission_id)
        return {"message": "权限删除成功", "success": True}


class FieldPermCommandHandler:
    """字段权限命令处理器"""

    def __init__(self, field_perm_repo: FieldPermRepository):
        self._repo = field_perm_repo

    def handle_create(self, command: CreateFieldPermCommand) -> dict:
        """处理创建字段权限"""
        if command.perm_type not in {0, 1, 2}:
            return {"success": False, "error": "无效的权限类型", "code": 400}

        import sqlite3

        field_perm = FieldPerm(
            resource=command.resource,
            field_name=command.field_name,
            field_label=command.field_label,
            role_id=command.role_id,
            perm_type=command.perm_type,
        )
        try:
            perm_id = self._repo.create(field_perm)
            return {"data": {"id": perm_id}, "message": "字段权限创建成功", "success": True}
        except sqlite3.IntegrityError:
            return {"success": False, "error": "该字段权限已存在（资源、字段名、角色组合唯一）", "code": 409}

    def handle_update(self, command: UpdateFieldPermCommand) -> dict:
        """处理更新字段权限"""
        existing = self._repo.get_by_id(command.perm_id)
        if not existing:
            return {"success": False, "error": "字段权限不存在", "code": 404}

        data: dict[str, Any] = {}
        if command.perm_type is not None:
            if command.perm_type not in {0, 1, 2}:
                return {"success": False, "error": "无效的权限类型", "code": 400}
            data["perm_type"] = command.perm_type
        if command.field_label is not None:
            data["field_label"] = command.field_label

        self._repo.update(command.perm_id, data)
        return {"message": "字段权限更新成功", "success": True}

    def handle_delete(self, command: DeleteFieldPermCommand) -> dict:
        """处理删除字段权限"""
        existing = self._repo.get_by_id(command.perm_id)
        if not existing:
            return {"success": False, "error": "字段权限不存在", "code": 404}

        self._repo.delete(command.perm_id)
        return {"message": "字段权限删除成功", "success": True}

    def handle_batch_save(self, command: BatchSaveFieldPermCommand) -> dict:
        """处理批量保存字段权限"""
        # 先删除该资源+角色的所有旧权限
        self._repo.delete_by_resource_and_role(command.resource, command.role_id)

        # 创建新权限
        field_perms = []
        for perm_data in command.perms:
            field_perm = FieldPerm(
                resource=command.resource,
                field_name=perm_data["fieldName"],
                field_label=perm_data.get("fieldLabel", ""),
                role_id=command.role_id,
                perm_type=perm_data["permType"],
            )
            field_perms.append(field_perm)

        if field_perms:
            self._repo.batch_create_or_update(field_perms)

        return {"message": "字段权限批量保存成功", "success": True}

    def handle_delete_by_resource(self, command: DeleteFieldPermsByResourceCommand) -> dict:
        """处理删除指定资源和角色的所有字段权限"""
        self._repo.delete_by_resource_and_role(command.resource, command.role_id)
        return {"message": "字段权限删除成功", "success": True}
