"""IAM 身份认证上下文 - 仓储接口"""

from abc import ABC, abstractmethod
from typing import Any

from ..domain.entities import ApiPerm, Field, FieldPerm, Permission, Role, User


class UserRepository(ABC):
    """用户仓储接口"""

    @abstractmethod
    def get_by_id(self, user_id: str) -> User | None:
        """根据ID获取用户"""
        ...

    @abstractmethod
    def get_by_username(self, username: str) -> User | None:
        """根据用户名获取用户"""
        ...

    @abstractmethod
    def get_by_email(self, email: str) -> User | None:
        """根据邮箱获取用户"""
        ...

    @abstractmethod
    def list_users(
        self,
        keyword: str | None = None,
        is_active: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[User], int]:
        """获取用户列表"""
        ...

    @abstractmethod
    def create(self, user: User) -> str:
        """创建用户"""
        ...

    @abstractmethod
    def update(self, user_id: str, data: dict[str, Any]) -> None:
        """更新用户"""
        ...

    @abstractmethod
    def delete(self, user_id: str) -> None:
        """删除用户"""
        ...

    @abstractmethod
    def exists_by_username(self, username: str) -> bool:
        """检查用户名是否存在"""
        ...

    @abstractmethod
    def exists_by_email(self, email: str) -> bool:
        """检查邮箱是否存在"""
        ...


class RoleRepository(ABC):
    """角色仓储接口"""

    @abstractmethod
    def get_by_id(self, role_id: str) -> Role | None:
        """根据ID获取角色"""
        ...

    @abstractmethod
    def get_by_code(self, code: str) -> Role | None:
        """根据代码获取角色"""
        ...

    @abstractmethod
    def list_roles(self, keyword: str | None = None) -> list[Role]:
        """获取角色列表"""
        ...

    @abstractmethod
    def create(self, role: Role) -> str:
        """创建角色"""
        ...

    @abstractmethod
    def update(self, role_id: str, data: dict[str, Any]) -> None:
        """更新角色"""
        ...

    @abstractmethod
    def delete(self, role_id: str) -> None:
        """删除角色"""
        ...

    @abstractmethod
    def exists_by_code(self, code: str) -> bool:
        """检查角色代码是否存在"""
        ...


class PermissionRepository(ABC):
    """权限仓储接口"""

    @abstractmethod
    def get_by_id(self, permission_id: str) -> Permission | None:
        """根据ID获取权限"""
        ...

    @abstractmethod
    def get_by_code(self, code: str) -> Permission | None:
        """根据代码获取权限"""
        ...

    @abstractmethod
    def list_permissions(self, resource: str | None = None) -> list[Permission]:
        """获取权限列表"""
        ...

    @abstractmethod
    def create(self, permission: Permission) -> str:
        """创建权限"""
        ...

    @abstractmethod
    def update(self, permission_id: str, data: dict[str, Any]) -> None:
        """更新权限"""
        ...

    @abstractmethod
    def delete(self, permission_id: str) -> None:
        """删除权限"""
        ...

    @abstractmethod
    def exists_by_code(self, code: str) -> bool:
        """检查权限代码是否存在"""
        ...


class FieldPermRepository(ABC):
    """字段权限仓储接口"""

    @abstractmethod
    def get_by_id(self, perm_id: str) -> FieldPerm | None:
        """根据ID获取字段权限"""
        ...

    @abstractmethod
    def get_by_resource_and_role(self, resource: str, role_id: str) -> list[FieldPerm]:
        """根据资源和角色获取字段权限列表"""
        ...

    @abstractmethod
    def get_by_role(self, role_id: str) -> list[FieldPerm]:
        """根据角色获取所有字段权限"""
        ...

    @abstractmethod
    def get_by_resource(self, resource: str) -> list[FieldPerm]:
        """根据资源获取所有字段权限"""
        ...

    @abstractmethod
    def create(self, field_perm: FieldPerm) -> str:
        """创建字段权限"""
        ...

    @abstractmethod
    def create_or_update(self, field_perm: FieldPerm) -> str:
        """创建或更新字段权限（upsert）"""
        ...

    @abstractmethod
    def batch_create_or_update(self, field_perms: list[FieldPerm]) -> list[str]:
        """批量创建或更新字段权限"""
        ...

    @abstractmethod
    def update(self, perm_id: str, data: dict[str, Any]) -> None:
        """更新字段权限"""
        ...

    @abstractmethod
    def delete(self, perm_id: str) -> None:
        """删除字段权限"""
        ...

    @abstractmethod
    def delete_by_resource_and_role(self, resource: str, role_id: str) -> None:
        """删除指定资源和角色的所有字段权限"""
        ...

    @abstractmethod
    def exists(self, resource: str, field_name: str, role_id: str) -> bool:
        """检查字段权限是否存在"""
        ...


class FieldRepository(ABC):
    """字段仓储接口"""

    @abstractmethod
    def get_by_id(self, field_id: str) -> Field | None:
        """根据ID获取字段"""
        ...

    @abstractmethod
    def get_by_resource(self, resource: str) -> list[Field]:
        """根据资源获取所有字段"""
        ...

    @abstractmethod
    def create(self, field: Field) -> str:
        """创建字段"""
        ...

    @abstractmethod
    def update(self, field_id: str, data: dict[str, Any]) -> None:
        """更新字段"""
        ...

    @abstractmethod
    def delete(self, field_id: str) -> None:
        """删除字段"""
        ...


class ApiPermRepository(ABC):
    """API 权限仓储接口（控制角色对 API 接口的访问权限）"""

    @abstractmethod
    def get_by_id(self, perm_id: str) -> "ApiPerm | None":
        """根据ID获取 API 权限"""
        ...

    @abstractmethod
    def get_by_resource_and_action(self, resource: str, action: str, role_id: str) -> "ApiPerm | None":
        """根据资源、操作和角色获取 API 权限"""
        ...

    @abstractmethod
    def get_by_resource_and_role(self, resource: str, role_id: str) -> list["ApiPerm"]:
        """根据资源和角色获取所有 API 权限"""
        ...

    @abstractmethod
    def get_by_role(self, role_id: str) -> list["ApiPerm"]:
        """根据角色获取所有 API 权限"""
        ...

    @abstractmethod
    def create(self, api_perm: "ApiPerm") -> str:
        """创建 API 权限"""
        ...

    @abstractmethod
    def update(self, perm_id: str, data: dict[str, Any]) -> None:
        """更新 API 权限"""
        ...

    @abstractmethod
    def delete(self, perm_id: str) -> None:
        """删除 API 权限"""
        ...

    @abstractmethod
    def delete_by_resource_and_role(self, resource: str, role_id: str) -> None:
        """删除指定资源和角色的所有 API 权限"""
        ...

    @abstractmethod
    def check_permission(self, role_ids: list[str], resource: str, action: str) -> int:
        """
        检查角色对资源的访问权限

        Args:
            role_ids: 角色ID列表
            resource: 资源标识
            action: 操作类型

        Returns:
            int: 0=禁止, 1=只读, 2=可写
        """
        ...
