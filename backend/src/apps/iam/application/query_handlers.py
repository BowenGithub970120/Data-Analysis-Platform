"""IAM 身份认证上下文 - 查询处理器"""

from ..domain.entities import FieldPerm
from ..domain.repositories import (
    FieldPermRepository,
    PermissionRepository,
    RoleRepository,
    UserRepository,
)
from ..domain.services import FieldPermDomainService
from .queries import (
    GetFieldPermByIdQuery,
    GetFieldPermsByResourceAndRolesQuery,
    GetMyFieldPermsQuery,
    GetPermissionByCodeQuery,
    GetPermissionByIdQuery,
    GetRoleByCodeQuery,
    GetRoleByIdQuery,
    GetUserByEmailQuery,
    GetUserByIdQuery,
    GetUserByUsernameQuery,
    GetUserPermissionsQuery,
    GetUserRolesQuery,
    ListFieldPermsQuery,
    ListPermissionsQuery,
    ListRolesQuery,
    ListUsersQuery,
    SearchUsersQuery,
)


class UserQueryHandler:
    """用户查询处理器"""

    def __init__(
        self,
        user_repo: UserRepository,
        role_repo: RoleRepository | None = None,
        permission_repo: PermissionRepository | None = None,
    ):
        self._user_repo = user_repo
        self._role_repo = role_repo
        self._permission_repo = permission_repo

    def handle_get_by_id(self, query: GetUserByIdQuery) -> dict:
        """处理根据ID获取用户"""
        user = self._user_repo.get_by_id(query.user_id)
        if not user:
            return {"success": False, "error": "用户不存在", "code": 404}
        return {"data": user.to_dict(), "success": True}

    def handle_get_by_username(self, query: GetUserByUsernameQuery) -> dict:
        """处理根据用户名获取用户"""
        user = self._user_repo.get_by_username(query.username)
        if not user:
            return {"success": False, "error": "用户不存在", "code": 404}
        return {"data": user.to_dict(), "success": True}

    def handle_get_by_email(self, query: GetUserByEmailQuery) -> dict:
        """处理根据邮箱获取用户"""
        user = self._user_repo.get_by_email(query.email)
        if not user:
            return {"success": False, "error": "用户不存在", "code": 404}
        return {"data": user.to_dict(), "success": True}

    def handle_list(self, query: ListUsersQuery) -> dict:
        """处理获取用户列表"""
        users, total = self._user_repo.list_users(
            keyword=query.keyword,
            is_active=query.is_active,
            page=query.page,
            page_size=query.page_size,
        )
        return {
            "data": [u.to_dict() for u in users],
            "total": total,
            "page": query.page,
            "pageSize": query.page_size,
            "success": True,
        }

    def handle_search(self, query: SearchUsersQuery) -> dict:
        """处理搜索用户"""
        users, total = self._user_repo.list_users(
            keyword=query.keyword,
            page=query.page,
            page_size=query.page_size,
        )
        return {
            "data": [u.to_dict() for u in users],
            "total": total,
            "page": query.page,
            "pageSize": query.page_size,
            "success": True,
        }

    def handle_get_roles(self, query: GetUserRolesQuery) -> dict:
        """处理获取用户角色"""
        user = self._user_repo.get_by_id(query.user_id)
        if not user:
            return {"success": False, "error": "用户不存在", "code": 404}

        roles = []
        if self._role_repo:
            for role_id in user.roles:
                role = self._role_repo.get_by_id(role_id)
                if role:
                    roles.append(role.to_dict())

        return {"data": roles, "success": True}

    def handle_get_permissions(self, query: GetUserPermissionsQuery) -> dict:
        """处理获取用户权限"""
        user = self._user_repo.get_by_id(query.user_id)
        if not user:
            return {"success": False, "error": "用户不存在", "code": 404}

        permissions = []
        if self._role_repo and self._permission_repo:
            from ..domain.services import AuthService

            permission_codes = AuthService.get_user_permissions(user, self._role_repo, self._permission_repo)
            for perm_code in permission_codes:
                perm = self._permission_repo.get_by_code(perm_code)
                if perm:
                    permissions.append(perm.to_dict())

        return {"data": permissions, "success": True}


class RoleQueryHandler:
    """角色查询处理器"""

    def __init__(self, role_repo: RoleRepository):
        self._role_repo = role_repo

    def handle_get_by_id(self, query: GetRoleByIdQuery) -> dict:
        """处理根据ID获取角色"""
        role = self._role_repo.get_by_id(query.role_id)
        if not role:
            return {"success": False, "error": "角色不存在", "code": 404}
        return {"data": role.to_dict(), "success": True}

    def handle_get_by_code(self, query: GetRoleByCodeQuery) -> dict:
        """处理根据代码获取角色"""
        role = self._role_repo.get_by_code(query.code)
        if not role:
            return {"success": False, "error": "角色不存在", "code": 404}
        return {"data": role.to_dict(), "success": True}

    def handle_list(self, query: ListRolesQuery) -> dict:
        """处理获取角色列表"""
        roles = self._role_repo.list_roles(keyword=query.keyword)
        return {"data": [r.to_dict() for r in roles], "success": True}


class PermissionQueryHandler:
    """权限查询处理器"""

    def __init__(self, permission_repo: PermissionRepository):
        self._permission_repo = permission_repo

    def handle_get_by_id(self, query: GetPermissionByIdQuery) -> dict:
        """处理根据ID获取权限"""
        permission = self._permission_repo.get_by_id(query.permission_id)
        if not permission:
            return {"success": False, "error": "权限不存在", "code": 404}
        return {"data": permission.to_dict(), "success": True}

    def handle_get_by_code(self, query: GetPermissionByCodeQuery) -> dict:
        """处理根据代码获取权限"""
        permission = self._permission_repo.get_by_code(query.code)
        if not permission:
            return {"success": False, "error": "权限不存在", "code": 404}
        return {"data": permission.to_dict(), "success": True}

    def handle_list(self, query: ListPermissionsQuery) -> dict:
        """处理获取权限列表"""
        permissions = self._permission_repo.list_permissions(resource=query.resource)
        return {"data": [p.to_dict() for p in permissions], "success": True}


class FieldPermQueryHandler:
    """字段权限查询处理器"""

    def __init__(self, field_perm_repo: FieldPermRepository):
        self._repo = field_perm_repo

    def handle_get_by_id(self, query: GetFieldPermByIdQuery) -> dict:
        """处理根据ID获取字段权限"""
        perm = self._repo.get_by_id(query.perm_id)
        if not perm:
            return {"success": False, "error": "字段权限不存在", "code": 404}
        return {"data": perm.to_dict(), "success": True}

    def handle_list(self, query: ListFieldPermsQuery) -> dict:
        """处理获取字段权限列表"""
        perms = []

        if query.resource and query.role_id:
            perms = self._repo.get_by_resource_and_role(query.resource, query.role_id)
        elif query.resource:
            perms = self._repo.get_by_resource(query.resource)
        elif query.role_id:
            perms = self._repo.get_by_role(query.role_id)
        else:
            # 返回空列表，避免无限制查询
            return {"data": [], "total": 0, "success": True}

        return {"data": [p.to_dict() for p in perms], "success": True}

    def handle_get_by_resource_and_roles(self, query: GetFieldPermsByResourceAndRolesQuery) -> dict:
        """处理根据资源和角色列表获取字段权限"""
        all_perms: list[FieldPerm] = []
        for role_id in query.role_ids:
            perms = self._repo.get_by_resource_and_role(query.resource, role_id)
            all_perms.extend(perms)

        # 合并权限
        merged = FieldPermDomainService.merge_permissions(all_perms)

        return {
            "data": {
                "resource": query.resource,
                "permissions": merged,
            },
            "success": True,
        }

    def handle_get_my_perms(self, query: GetMyFieldPermsQuery) -> dict:
        """处理获取当前用户的字段权限"""
        if not query.role_ids:
            return {"data": {"resource": query.resource, "permissions": {}}, "success": True}

        all_perms: list[FieldPerm] = []
        for role_id in query.role_ids:
            perms = self._repo.get_by_resource_and_role(query.resource, role_id)
            all_perms.extend(perms)

        # 合并权限
        merged = FieldPermDomainService.merge_permissions(all_perms)

        return {
            "data": {
                "resource": query.resource,
                "permissions": merged,
                "editableFields": FieldPermDomainService.filter_editable_fields(merged),
                "readonlyFields": FieldPermDomainService.filter_readonly_fields(merged),
                "hiddenFields": FieldPermDomainService.filter_hidden_fields(merged),
            },
            "success": True,
        }
