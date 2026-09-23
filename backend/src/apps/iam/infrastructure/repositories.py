"""IAM 身份认证上下文 - 仓储实现"""

import json
import sqlite3
import uuid
from datetime import datetime, timezone


def _isoformat(value):
    """兼容 str / datetime / None 的 ISO 格式化（DB TEXT 列安全）。"""
    if value is None:
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def _safe_fromisoformat(value):
    """安全解析 ISO 时间字符串，失败返回 None。"""
    if not value:
        return None
    try:
        from datetime import datetime as _dt

        return _dt.fromisoformat(value)
    except (ValueError, TypeError):
        return None


from pathlib import Path
from typing import Any

from backend.src.shared.core.config import settings

from ..domain.entities import Field, FieldPerm, Permission, Role, User
from ..domain.repositories import (
    FieldPermRepository,
    FieldRepository,
    PermissionRepository,
    RoleRepository,
    UserRepository,
)


class SQLiteUserRepository(UserRepository):
    """用户 SQLite 仓储实现"""

    _DB_DIR = Path(settings.DB_DIR)

    def __init__(self) -> None:
        db_path = self._DB_DIR / "iam.db"
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        """初始化数据库"""
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS iam_users (
                id TEXT PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                is_active INTEGER DEFAULT 1,
                is_superuser INTEGER DEFAULT 0,
                roles TEXT DEFAULT '[]',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                last_login TEXT
            )
        """)
        self._conn.commit()

    def _row_to_user(self, row: sqlite3.Row) -> User:
        """将数据库行转换为用户实体"""
        return User(
            id=row["id"],
            username=row["username"],
            email=row["email"],
            password_hash=row["password_hash"],
            salt=row["salt"],
            is_active=bool(row["is_active"]),
            is_superuser=bool(row["is_superuser"]),
            roles=json.loads(row["roles"]) if row["roles"] else [],
            created_at=_safe_fromisoformat(row["created_at"]),
            updated_at=_safe_fromisoformat(row["updated_at"]),
            last_login=_safe_fromisoformat(row["last_login"]) if row["last_login"] else None,
        )

    def get_by_id(self, user_id: str) -> User | None:
        """根据ID获取用户"""
        cursor = self._conn.cursor()
        cursor.execute("SELECT * FROM iam_users WHERE id = ?", (user_id,))
        row = cursor.fetchone()
        return self._row_to_user(row) if row else None

    def get_by_username(self, username: str) -> User | None:
        """根据用户名获取用户"""
        cursor = self._conn.cursor()
        cursor.execute("SELECT * FROM iam_users WHERE username = ?", (username,))
        row = cursor.fetchone()
        return self._row_to_user(row) if row else None

    def get_by_email(self, email: str) -> User | None:
        """根据邮箱获取用户"""
        cursor = self._conn.cursor()
        cursor.execute("SELECT * FROM iam_users WHERE email = ?", (email,))
        row = cursor.fetchone()
        return self._row_to_user(row) if row else None

    def list_users(
        self,
        keyword: str | None = None,
        is_active: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[User], int]:
        """获取用户列表"""
        offset = (page - 1) * page_size

        # 构建查询条件
        where_clauses = []
        params: list[Any] = []

        if keyword:
            where_clauses.append("(username LIKE ? OR email LIKE ?)")
            params.extend([f"%{keyword}%", f"%{keyword}%"])
        if is_active is not None:
            where_clauses.append("is_active = ?")
            params.append(1 if is_active else 0)

        where_sql = "WHERE " + " AND ".join(where_clauses) if where_clauses else ""

        cursor = self._conn.cursor()

        # 获取总数
        cursor.execute(f"SELECT COUNT(*) FROM iam_users {where_sql}", params)
        total = cursor.fetchone()[0]

        # 获取分页数据
        cursor.execute(
            f"""
            SELECT * FROM iam_users
            {where_sql}
            ORDER BY created_at DESC
            LIMIT ? OFFSET ?
            """,
            (*params, page_size, offset),
        )
        rows = cursor.fetchall()

        users = [self._row_to_user(row) for row in rows]
        return users, total

    def create(self, user: User) -> str:
        """创建用户"""
        import uuid

        if not user.id:
            user.id = str(uuid.uuid4())

        self._conn.execute(
            """
            INSERT INTO iam_users (
                id, username, email, password_hash, salt,
                is_active, is_superuser, roles,
                created_at, updated_at, last_login
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user.id,
                user.username,
                user.email,
                user.password_hash,
                user.salt,
                1 if user.is_active else 0,
                1 if user.is_superuser else 0,
                str(user.roles),
                user.created_at.isoformat(),
                user.updated_at.isoformat(),
                user.last_login.isoformat() if user.last_login else None,
            ),
        )
        self._conn.commit()
        return user.id

    def update(self, user_id: str, data: dict[str, Any]) -> None:
        """更新用户"""
        set_clauses = []
        params: list[Any] = []

        field_mapping = {
            "username": "username",
            "email": "email",
            "password_hash": "password_hash",
            "salt": "salt",
            "is_active": "is_active",
            "is_superuser": "is_superuser",
            "roles": "roles",
            "last_login": "last_login",
        }

        for key, value in data.items():
            db_field = field_mapping.get(key, key)
            set_clauses.append(f"{db_field} = ?")
            if key == "is_active" or key == "is_superuser":
                params.append(1 if value else 0)
            elif key == "roles":
                params.append(str(value))
            elif key == "last_login":
                params.append(_isoformat(value))
            else:
                params.append(value)

        set_clauses.append("updated_at = ?")
        params.append(datetime.now(timezone.utc).isoformat())
        params.append(user_id)

        self._conn.execute(
            f"UPDATE iam_users SET {', '.join(set_clauses)} WHERE id = ?",
            params,
        )
        self._conn.commit()

    def delete(self, user_id: str) -> None:
        """删除用户"""
        self._conn.execute("DELETE FROM iam_users WHERE id = ?", (user_id,))
        self._conn.commit()

    def exists_by_username(self, username: str) -> bool:
        """检查用户名是否存在"""
        cursor = self._conn.cursor()
        cursor.execute("SELECT 1 FROM iam_users WHERE username = ?", (username,))
        return cursor.fetchone() is not None

    def exists_by_email(self, email: str) -> bool:
        """检查邮箱是否存在"""
        cursor = self._conn.cursor()
        cursor.execute("SELECT 1 FROM iam_users WHERE email = ?", (email,))
        return cursor.fetchone() is not None


class SQLiteRoleRepository(RoleRepository):
    """角色 SQLite 仓储实现"""

    _DB_DIR = Path(settings.DB_DIR)

    def __init__(self) -> None:
        db_path = self._DB_DIR / "iam.db"
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        """初始化数据库"""
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS iam_roles (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                code TEXT UNIQUE NOT NULL,
                description TEXT,
                permissions TEXT DEFAULT '[]',
                is_system INTEGER DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        self._conn.commit()

    def _row_to_role(self, row: sqlite3.Row) -> Role:
        """将数据库行转换为角色实体"""
        return Role(
            id=row["id"],
            name=row["name"],
            code=row["code"],
            description=row["description"] or "",
            permissions=json.loads(row["permissions"]) if row["permissions"] else [],
            is_system=bool(row["is_system"]),
            created_at=_safe_fromisoformat(row["created_at"]),
            updated_at=_safe_fromisoformat(row["updated_at"]),
        )

    def get_by_id(self, role_id: str) -> Role | None:
        """根据ID获取角色"""
        cursor = self._conn.cursor()
        cursor.execute("SELECT * FROM iam_roles WHERE id = ?", (role_id,))
        row = cursor.fetchone()
        return self._row_to_role(row) if row else None

    def get_by_code(self, code: str) -> Role | None:
        """根据代码获取角色"""
        cursor = self._conn.cursor()
        cursor.execute("SELECT * FROM iam_roles WHERE code = ?", (code,))
        row = cursor.fetchone()
        return self._row_to_role(row) if row else None

    def list_roles(self, keyword: str | None = None) -> list[Role]:
        """获取角色列表"""
        cursor = self._conn.cursor()

        if keyword:
            cursor.execute(
                "SELECT * FROM iam_roles WHERE name LIKE ? OR code LIKE ? ORDER BY created_at DESC",
                (f"%{keyword}%", f"%{keyword}%"),
            )
        else:
            cursor.execute("SELECT * FROM iam_roles ORDER BY created_at DESC")

        rows = cursor.fetchall()
        return [self._row_to_role(row) for row in rows]

    def create(self, role: Role) -> str:
        """创建角色"""
        import uuid

        if not role.id:
            role.id = str(uuid.uuid4())

        self._conn.execute(
            """
            INSERT INTO iam_roles (
                id, name, code, description, permissions,
                is_system, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                role.id,
                role.name,
                role.code,
                role.description,
                str(role.permissions),
                1 if role.is_system else 0,
                role.created_at.isoformat(),
                role.updated_at.isoformat(),
            ),
        )
        self._conn.commit()
        return role.id

    def update(self, role_id: str, data: dict[str, Any]) -> None:
        """更新角色"""
        set_clauses = []
        params: list[Any] = []

        field_mapping = {
            "name": "name",
            "description": "description",
            "permissions": "permissions",
        }

        for key, value in data.items():
            if key in field_mapping:
                set_clauses.append(f"{field_mapping[key]} = ?")
                if key == "permissions":
                    params.append(str(value))
                else:
                    params.append(value)

        set_clauses.append("updated_at = ?")
        params.append(datetime.now(timezone.utc).isoformat())
        params.append(role_id)

        self._conn.execute(
            f"UPDATE iam_roles SET {', '.join(set_clauses)} WHERE id = ?",
            params,
        )
        self._conn.commit()

    def delete(self, role_id: str) -> None:
        """删除角色"""
        self._conn.execute("DELETE FROM iam_roles WHERE id = ?", (role_id,))
        self._conn.commit()

    def exists_by_code(self, code: str) -> bool:
        """检查角色代码是否存在"""
        cursor = self._conn.cursor()
        cursor.execute("SELECT 1 FROM iam_roles WHERE code = ?", (code,))
        return cursor.fetchone() is not None


class SQLitePermissionRepository(PermissionRepository):
    """权限 SQLite 仓储实现"""

    _DB_DIR = Path(settings.DB_DIR)

    def __init__(self) -> None:
        db_path = self._DB_DIR / "iam.db"
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        """初始化数据库"""
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS iam_permissions (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                code TEXT UNIQUE NOT NULL,
                description TEXT,
                resource TEXT,
                action TEXT,
                scope TEXT DEFAULT 'own',
                is_system INTEGER DEFAULT 0,
                created_at TEXT NOT NULL
            )
        """)
        self._conn.commit()

    def _row_to_permission(self, row: sqlite3.Row) -> Permission:
        """将数据库行转换为权限实体"""
        return Permission(
            id=row["id"],
            name=row["name"],
            code=row["code"],
            description=row["description"] or "",
            resource=row["resource"] or "",
            action=row["action"] or "",
            scope=row["scope"] or "own",
            is_system=bool(row["is_system"]),
            created_at=_safe_fromisoformat(row["created_at"]),
        )

    def get_by_id(self, permission_id: str) -> Permission | None:
        """根据ID获取权限"""
        cursor = self._conn.cursor()
        cursor.execute("SELECT * FROM iam_permissions WHERE id = ?", (permission_id,))
        row = cursor.fetchone()
        return self._row_to_permission(row) if row else None

    def get_by_code(self, code: str) -> Permission | None:
        """根据代码获取权限"""
        cursor = self._conn.cursor()
        cursor.execute("SELECT * FROM iam_permissions WHERE code = ?", (code,))
        row = cursor.fetchone()
        return self._row_to_permission(row) if row else None

    def list_permissions(self, resource: str | None = None) -> list[Permission]:
        """获取权限列表"""
        cursor = self._conn.cursor()

        if resource:
            cursor.execute(
                "SELECT * FROM iam_permissions WHERE resource = ? ORDER BY created_at DESC",
                (resource,),
            )
        else:
            cursor.execute("SELECT * FROM iam_permissions ORDER BY created_at DESC")

        rows = cursor.fetchall()
        return [self._row_to_permission(row) for row in rows]

    def create(self, permission: Permission) -> str:
        """创建权限"""
        import uuid

        if not permission.id:
            permission.id = str(uuid.uuid4())

        self._conn.execute(
            """
            INSERT INTO iam_permissions (
                id, name, code, description, resource,
                action, scope, is_system, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                permission.id,
                permission.name,
                permission.code,
                permission.description,
                permission.resource,
                permission.action,
                permission.scope,
                1 if permission.is_system else 0,
                permission.created_at.isoformat(),
            ),
        )
        self._conn.commit()
        return permission.id

    def update(self, permission_id: str, data: dict[str, Any]) -> None:
        """更新权限"""
        set_clauses = []
        params: list[Any] = []

        field_mapping = {
            "name": "name",
            "description": "description",
            "scope": "scope",
        }

        for key, value in data.items():
            if key in field_mapping:
                set_clauses.append(f"{field_mapping[key]} = ?")
                params.append(value)

        params.append(permission_id)

        self._conn.execute(
            f"UPDATE iam_permissions SET {', '.join(set_clauses)} WHERE id = ?",
            params,
        )
        self._conn.commit()

    def delete(self, permission_id: str) -> None:
        """删除权限"""
        self._conn.execute("DELETE FROM iam_permissions WHERE id = ?", (permission_id,))
        self._conn.commit()

    def exists_by_code(self, code: str) -> bool:
        """检查权限代码是否存在"""
        cursor = self._conn.cursor()
        cursor.execute("SELECT 1 FROM iam_permissions WHERE code = ?", (code,))
        return cursor.fetchone() is not None


class SQLiteFieldPermRepository(FieldPermRepository):
    """字段权限 SQLite 仓储实现"""

    _DB_DIR = Path(settings.DB_DIR)

    def __init__(self) -> None:
        db_path = self._DB_DIR / "iam.db"
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        """初始化数据库"""
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS iam_field_perms (
                id TEXT PRIMARY KEY,
                resource TEXT NOT NULL,
                field_name TEXT NOT NULL,
                field_label TEXT DEFAULT '',
                role_id TEXT NOT NULL,
                perm_type INTEGER DEFAULT 2,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(resource, field_name, role_id)
            )
        """)
        self._conn.commit()

    def _row_to_field_perm(self, row: sqlite3.Row) -> FieldPerm:
        """将数据库行转换为字段权限实体"""
        return FieldPerm(
            id=row["id"],
            resource=row["resource"],
            field_name=row["field_name"],
            field_label=row["field_label"] or "",
            role_id=row["role_id"],
            perm_type=row["perm_type"],
            created_at=_safe_fromisoformat(row["created_at"]),
            updated_at=_safe_fromisoformat(row["updated_at"]),
        )

    def get_by_id(self, perm_id: str) -> FieldPerm | None:
        """根据ID获取字段权限"""
        cursor = self._conn.cursor()
        cursor.execute("SELECT * FROM iam_field_perms WHERE id = ?", (perm_id,))
        row = cursor.fetchone()
        return self._row_to_field_perm(row) if row else None

    def get_by_resource_and_role(self, resource: str, role_id: str) -> list[FieldPerm]:
        """根据资源和角色获取字段权限列表"""
        cursor = self._conn.cursor()
        cursor.execute(
            "SELECT * FROM iam_field_perms WHERE resource = ? AND role_id = ?",
            (resource, role_id),
        )
        rows = cursor.fetchall()
        return [self._row_to_field_perm(row) for row in rows]

    def get_by_role(self, role_id: str) -> list[FieldPerm]:
        """根据角色获取所有字段权限"""
        cursor = self._conn.cursor()
        cursor.execute("SELECT * FROM iam_field_perms WHERE role_id = ?", (role_id,))
        rows = cursor.fetchall()
        return [self._row_to_field_perm(row) for row in rows]

    def get_by_resource(self, resource: str) -> list[FieldPerm]:
        """根据资源获取所有字段权限"""
        cursor = self._conn.cursor()
        cursor.execute("SELECT * FROM iam_field_perms WHERE resource = ?", (resource,))
        rows = cursor.fetchall()
        return [self._row_to_field_perm(row) for row in rows]

    def create(self, field_perm: FieldPerm) -> str:
        """创建字段权限"""
        if not field_perm.id:
            field_perm.id = str(uuid.uuid4())

        self._conn.execute(
            """
            INSERT INTO iam_field_perms (
                id, resource, field_name, field_label, role_id,
                perm_type, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                field_perm.id,
                field_perm.resource,
                field_perm.field_name,
                field_perm.field_label,
                field_perm.role_id,
                field_perm.perm_type,
                field_perm.created_at.isoformat(),
                field_perm.updated_at.isoformat(),
            ),
        )
        self._conn.commit()
        return field_perm.id

    def create_or_update(self, field_perm: FieldPerm) -> str:
        """创建或更新字段权限（upsert）"""
        if not field_perm.id:
            field_perm.id = str(uuid.uuid4())

        # 检查是否存在
        cursor = self._conn.cursor()
        cursor.execute(
            "SELECT id FROM iam_field_perms WHERE resource = ? AND field_name = ? AND role_id = ?",
            (field_perm.resource, field_perm.field_name, field_perm.role_id),
        )
        existing = cursor.fetchone()

        if existing:
            # 更新
            field_perm.id = existing["id"]
            field_perm.updated_at = datetime.now(timezone.utc)
            self._conn.execute(
                """
                UPDATE iam_field_perms SET
                    field_label = ?, perm_type = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    field_perm.field_label,
                    field_perm.perm_type,
                    field_perm.updated_at.isoformat(),
                    field_perm.id,
                ),
            )
        else:
            # 创建
            field_perm.created_at = datetime.now(timezone.utc)
            field_perm.updated_at = field_perm.created_at
            self._conn.execute(
                """
                INSERT INTO iam_field_perms (
                    id, resource, field_name, field_label, role_id,
                    perm_type, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    field_perm.id,
                    field_perm.resource,
                    field_perm.field_name,
                    field_perm.field_label,
                    field_perm.role_id,
                    field_perm.perm_type,
                    field_perm.created_at.isoformat(),
                    field_perm.updated_at.isoformat(),
                ),
            )

        self._conn.commit()
        return field_perm.id

    def batch_create_or_update(self, field_perms: list[FieldPerm]) -> list[str]:
        """批量创建或更新字段权限"""
        ids = []
        for perm in field_perms:
            perm_id = self.create_or_update(perm)
            ids.append(perm_id)
        return ids

    def update(self, perm_id: str, data: dict[str, Any]) -> None:
        """更新字段权限"""
        set_clauses = []
        params: list[Any] = []

        field_mapping = {
            "field_label": "field_label",
            "perm_type": "perm_type",
        }

        for key, value in data.items():
            if key in field_mapping:
                set_clauses.append(f"{field_mapping[key]} = ?")
                params.append(value)

        set_clauses.append("updated_at = ?")
        params.append(datetime.now(timezone.utc).isoformat())
        params.append(perm_id)

        self._conn.execute(
            f"UPDATE iam_field_perms SET {', '.join(set_clauses)} WHERE id = ?",
            params,
        )
        self._conn.commit()

    def delete(self, perm_id: str) -> None:
        """删除字段权限"""
        self._conn.execute("DELETE FROM iam_field_perms WHERE id = ?", (perm_id,))
        self._conn.commit()

    def delete_by_resource_and_role(self, resource: str, role_id: str) -> None:
        """删除指定资源和角色的所有字段权限"""
        self._conn.execute(
            "DELETE FROM iam_field_perms WHERE resource = ? AND role_id = ?",
            (resource, role_id),
        )
        self._conn.commit()

    def exists(self, resource: str, field_name: str, role_id: str) -> bool:
        """检查字段权限是否存在"""
        cursor = self._conn.cursor()
        cursor.execute(
            "SELECT 1 FROM iam_field_perms WHERE resource = ? AND field_name = ? AND role_id = ?",
            (resource, field_name, role_id),
        )
        return cursor.fetchone() is not None


class SQLiteFieldRepository(FieldRepository):
    """字段 SQLite 仓储实现"""

    _DB_DIR = Path(settings.DB_DIR)

    def __init__(self) -> None:
        db_path = self._DB_DIR / "iam.db"
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        """初始化数据库"""
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS iam_fields (
                id TEXT PRIMARY KEY,
                resource TEXT NOT NULL,
                name TEXT NOT NULL,
                label TEXT NOT NULL,
                data_type TEXT DEFAULT 'string',
                is_required INTEGER DEFAULT 0,
                is_system INTEGER DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        self._conn.commit()

    def _row_to_field(self, row: sqlite3.Row) -> Field:
        """将数据库行转换为字段实体"""
        return Field(
            id=row["id"],
            resource=row["resource"],
            name=row["name"],
            label=row["label"],
            data_type=row["data_type"] or "string",
            is_required=bool(row["is_required"]),
            is_system=bool(row["is_system"]),
            created_at=_safe_fromisoformat(row["created_at"]),
            updated_at=_safe_fromisoformat(row["updated_at"]),
        )

    def get_by_id(self, field_id: str) -> Field | None:
        """根据ID获取字段"""
        cursor = self._conn.cursor()
        cursor.execute("SELECT * FROM iam_fields WHERE id = ?", (field_id,))
        row = cursor.fetchone()
        return self._row_to_field(row) if row else None

    def get_by_resource(self, resource: str) -> list[Field]:
        """根据资源获取所有字段"""
        cursor = self._conn.cursor()
        cursor.execute("SELECT * FROM iam_fields WHERE resource = ? ORDER BY created_at", (resource,))
        rows = cursor.fetchall()
        return [self._row_to_field(row) for row in rows]

    def create(self, field: Field) -> str:
        """创建字段"""
        if not field.id:
            field.id = str(uuid.uuid4())

        self._conn.execute(
            """
            INSERT INTO iam_fields (
                id, resource, name, label, data_type,
                is_required, is_system, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                field.id,
                field.resource,
                field.name,
                field.label,
                field.data_type,
                1 if field.is_required else 0,
                1 if field.is_system else 0,
                field.created_at.isoformat(),
                field.updated_at.isoformat(),
            ),
        )
        self._conn.commit()
        return field.id

    def update(self, field_id: str, data: dict[str, Any]) -> None:
        """更新字段"""
        set_clauses = []
        params: list[Any] = []

        field_mapping = {
            "name": "name",
            "label": "label",
            "data_type": "data_type",
            "is_required": "is_required",
        }

        for key, value in data.items():
            if key in field_mapping:
                set_clauses.append(f"{field_mapping[key]} = ?")
                if key == "is_required":
                    params.append(1 if value else 0)
                else:
                    params.append(value)

        set_clauses.append("updated_at = ?")
        params.append(datetime.now(timezone.utc).isoformat())
        params.append(field_id)

        self._conn.execute(
            f"UPDATE iam_fields SET {', '.join(set_clauses)} WHERE id = ?",
            params,
        )
        self._conn.commit()

    def delete(self, field_id: str) -> None:
        """删除字段"""
        self._conn.execute("DELETE FROM iam_fields WHERE id = ?", (field_id,))
        self._conn.commit()


# ── Supabase Role Repository ─────────────────────────────────────────────


class SupabaseRoleRepository(RoleRepository):
    """角色 Supabase 仓储实现 — 直连 public.roles 表

    替代 SQLiteRoleRepository，读写统一的 public.roles 表，
    确保与 sys_role_menu / sys_role_user 的外键一致性。
    """

    def __init__(self) -> None:
        self._client = None  # 懒加载

    @property
    def _supabase(self):
        """懒加载 Supabase client（避免循环导入）"""
        if self._client is None:
            from backend.src.shared.core.helpers import get_supabase

            self._client = get_supabase()
        return self._client

    # ── 行 → 实体映射 ──────────────────────────────────────────────

    @staticmethod
    def _row_to_role(row: dict) -> Role:
        """Supabase 行 → Role 实体

        public.roles 字段映射:
            role_name  → name
            role_code  → code
            role_type  → is_system (super_admin/admin 视为系统角色)
        """
        role_type = row.get("role_type", "")
        return Role(
            id=row["id"],
            name=row.get("role_name", ""),
            code=row.get("role_code", ""),
            description=row.get("description") or "",
            permissions=[],  # public.roles 无 permissions 列
            is_system=role_type in ("super_admin", "admin"),
            created_at=_safe_fromisoformat(row.get("created_at")),
            updated_at=_safe_fromisoformat(row.get("updated_at")),
        )

    # ── 查询 ───────────────────────────────────────────────────────

    def get_by_id(self, role_id: str) -> Role | None:
        result = self._supabase.table("roles").select("*").eq("id", role_id).maybe_single().execute()
        if not result.data:
            return None
        return self._row_to_role(result.data)

    def get_by_code(self, code: str) -> Role | None:
        result = self._supabase.table("roles").select("*").eq("role_code", code).maybe_single().execute()
        if not result.data:
            return None
        return self._row_to_role(result.data)

    def list_roles(self, keyword: str | None = None) -> list[Role]:
        query = self._supabase.table("roles").select("*").order("created_at", desc=True)
        if keyword:
            query = query.or_(f"role_name.ilike.%{keyword}%,role_code.ilike.%{keyword}%")
        result = query.execute()
        return [self._row_to_role(r) for r in (result.data or [])]

    def exists_by_code(self, code: str) -> bool:
        result = self._supabase.table("roles").select("id", count="exact").eq("role_code", code).execute()
        return (result.count or 0) > 0

    # ── 写操作 ─────────────────────────────────────────────────────

    def create(self, role: Role) -> str:
        import uuid as _uuid

        if not role.id:
            role.id = str(_uuid.uuid4())

        payload = {
            "id": role.id,
            "role_name": role.name,
            "role_code": role.code,
            "description": role.description,
            "role_type": "custom",
            "enabled": True,
        }
        result = self._supabase.table("roles").insert(payload).execute()
        if not result.data:
            raise RuntimeError(f"创建角色失败: {role.code}")
        return role.id

    def update(self, role_id: str, data: dict[str, Any]) -> None:
        payload: dict[str, Any] = {"updated_at": datetime.now(timezone.utc).isoformat()}

        field_mapping = {
            "name": "role_name",
            "description": "description",
        }
        for py_key, db_key in field_mapping.items():
            if py_key in data:
                payload[db_key] = data[py_key]

        # permissions 在 public.roles 中无对应列，忽略
        if not payload:
            return

        self._supabase.table("roles").update(payload).eq("id", role_id).execute()

    def delete(self, role_id: str) -> None:
        self._supabase.table("roles").delete().eq("id", role_id).execute()
