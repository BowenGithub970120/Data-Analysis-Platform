"""代码生成器上下文 - 数据库内省器

读取 information_schema 获取表结构信息。
如果数据库不可用，返回 mock 数据。
"""

import logging
from typing import Any

from backend.src.shared.common.sql_helpers import safe_identifier

logger = logging.getLogger(__name__)


class DBIntrospector:
    """数据库内省器"""

    def __init__(self) -> None:
        self._db_available: bool | None = None
        self._mock_tables = [
            {"tableName": "users", "tableComment": "用户表", "engine": "InnoDB", "createTime": "2026-01-01 00:00:00"},
            {"tableName": "roles", "tableComment": "角色表", "engine": "InnoDB", "createTime": "2026-01-01 00:00:00"},
            {
                "tableName": "permissions",
                "tableComment": "权限表",
                "engine": "InnoDB",
                "createTime": "2026-01-01 00:00:00",
            },
            {
                "tableName": "articles",
                "tableComment": "文章表",
                "engine": "InnoDB",
                "createTime": "2026-01-15 10:30:00",
            },
            {
                "tableName": "categories",
                "tableComment": "分类表",
                "engine": "InnoDB",
                "createTime": "2026-01-15 10:30:00",
            },
        ]
        self._mock_columns: dict[str, list[dict[str, Any]]] = {
            "users": [
                {
                    "columnName": "id",
                    "columnComment": "主键ID",
                    "columnType": "uuid",
                    "columnKey": "PRI",
                    "isNullable": False,
                    "isPk": True,
                },
                {
                    "columnName": "username",
                    "columnComment": "用户名",
                    "columnType": "varchar",
                    "columnKey": "UNI",
                    "isNullable": False,
                    "isPk": False,
                },
                {
                    "columnName": "email",
                    "columnComment": "邮箱",
                    "columnType": "varchar",
                    "columnKey": "UNI",
                    "isNullable": False,
                    "isPk": False,
                },
                {
                    "columnName": "password_hash",
                    "columnComment": "密码哈希",
                    "columnType": "varchar",
                    "columnKey": "",
                    "isNullable": False,
                    "isPk": False,
                },
                {
                    "columnName": "is_active",
                    "columnComment": "是否激活",
                    "columnType": "boolean",
                    "columnKey": "",
                    "isNullable": False,
                    "isPk": False,
                },
                {
                    "columnName": "created_at",
                    "columnComment": "创建时间",
                    "columnType": "timestamp",
                    "columnKey": "",
                    "isNullable": False,
                    "isPk": False,
                },
                {
                    "columnName": "updated_at",
                    "columnComment": "更新时间",
                    "columnType": "timestamp",
                    "columnKey": "",
                    "isNullable": False,
                    "isPk": False,
                },
            ],
            "roles": [
                {
                    "columnName": "id",
                    "columnComment": "主键ID",
                    "columnType": "uuid",
                    "columnKey": "PRI",
                    "isNullable": False,
                    "isPk": True,
                },
                {
                    "columnName": "name",
                    "columnComment": "角色名称",
                    "columnType": "varchar",
                    "columnKey": "UNI",
                    "isNullable": False,
                    "isPk": False,
                },
                {
                    "columnName": "code",
                    "columnComment": "角色代码",
                    "columnType": "varchar",
                    "columnKey": "UNI",
                    "isNullable": False,
                    "isPk": False,
                },
                {
                    "columnName": "description",
                    "columnComment": "描述",
                    "columnType": "text",
                    "columnKey": "",
                    "isNullable": True,
                    "isPk": False,
                },
                {
                    "columnName": "created_at",
                    "columnComment": "创建时间",
                    "columnType": "timestamp",
                    "columnKey": "",
                    "isNullable": False,
                    "isPk": False,
                },
            ],
            "permissions": [
                {
                    "columnName": "id",
                    "columnComment": "主键ID",
                    "columnType": "uuid",
                    "columnKey": "PRI",
                    "isNullable": False,
                    "isPk": True,
                },
                {
                    "columnName": "name",
                    "columnComment": "权限名称",
                    "columnType": "varchar",
                    "columnKey": "UNI",
                    "isNullable": False,
                    "isPk": False,
                },
                {
                    "columnName": "code",
                    "columnComment": "权限代码",
                    "columnType": "varchar",
                    "columnKey": "UNI",
                    "isNullable": False,
                    "isPk": False,
                },
                {
                    "columnName": "resource",
                    "columnComment": "资源标识",
                    "columnType": "varchar",
                    "columnKey": "",
                    "isNullable": True,
                    "isPk": False,
                },
                {
                    "columnName": "action",
                    "columnComment": "操作类型",
                    "columnType": "varchar",
                    "columnKey": "",
                    "isNullable": True,
                    "isPk": False,
                },
            ],
            "articles": [
                {
                    "columnName": "id",
                    "columnComment": "主键ID",
                    "columnType": "uuid",
                    "columnKey": "PRI",
                    "isNullable": False,
                    "isPk": True,
                },
                {
                    "columnName": "title",
                    "columnComment": "文章标题",
                    "columnType": "varchar",
                    "columnKey": "",
                    "isNullable": False,
                    "isPk": False,
                },
                {
                    "columnName": "content",
                    "columnComment": "文章内容",
                    "columnType": "text",
                    "columnKey": "",
                    "isNullable": True,
                    "isPk": False,
                },
                {
                    "columnName": "author_id",
                    "columnComment": "作者ID",
                    "columnType": "uuid",
                    "columnKey": "MUL",
                    "isNullable": True,
                    "isPk": False,
                },
                {
                    "columnName": "status",
                    "columnComment": "状态",
                    "columnType": "integer",
                    "columnKey": "",
                    "isNullable": False,
                    "isPk": False,
                },
                {
                    "columnName": "published_at",
                    "columnComment": "发布时间",
                    "columnType": "timestamp",
                    "columnKey": "",
                    "isNullable": True,
                    "isPk": False,
                },
                {
                    "columnName": "created_at",
                    "columnComment": "创建时间",
                    "columnType": "timestamp",
                    "columnKey": "",
                    "isNullable": False,
                    "isPk": False,
                },
            ],
            "categories": [
                {
                    "columnName": "id",
                    "columnComment": "主键ID",
                    "columnType": "uuid",
                    "columnKey": "PRI",
                    "isNullable": False,
                    "isPk": True,
                },
                {
                    "columnName": "name",
                    "columnComment": "分类名称",
                    "columnType": "varchar",
                    "columnKey": "UNI",
                    "isNullable": False,
                    "isPk": False,
                },
                {
                    "columnName": "slug",
                    "columnComment": "URL别名",
                    "columnType": "varchar",
                    "columnKey": "UNI",
                    "isNullable": False,
                    "isPk": False,
                },
                {
                    "columnName": "parent_id",
                    "columnComment": "父级ID",
                    "columnType": "uuid",
                    "columnKey": "MUL",
                    "isNullable": True,
                    "isPk": False,
                },
                {
                    "columnName": "sort_order",
                    "columnComment": "排序",
                    "columnType": "integer",
                    "columnKey": "",
                    "isNullable": True,
                    "isPk": False,
                },
            ],
        }

    def _check_db_available(self) -> bool:
        """检查数据库是否可用"""
        if self._db_available is not None:
            return self._db_available

        try:
            import sqlite3

            from backend.src.shared.core.config import settings

            db_path = settings.DB_DIR / "unified.db"
            conn = sqlite3.connect(str(db_path), timeout=2)
            conn.execute("SELECT 1")
            conn.close()
            self._db_available = True
        except Exception as _exc:
            logger.info("DB not available, using mock data for code generator")
            self._db_available = False

        return self._db_available

    def get_tables(self, keyword: str | None = None) -> list[dict[str, Any]]:
        """获取表列表"""
        if not self._check_db_available():
            tables = self._mock_tables
        else:
            tables = self._get_tables_from_db()

        if keyword:
            kw = keyword.lower()
            tables = [
                t for t in tables if kw in t.get("tableName", "").lower() or kw in t.get("tableComment", "").lower()
            ]
        return tables

    def get_columns(self, table_name: str) -> list[dict[str, Any]]:
        """获取表的字段列表"""
        if not self._check_db_available():
            return self._mock_columns.get(table_name, [])
        return self._get_columns_from_db(table_name)

    def _get_tables_from_db(self) -> list[dict[str, Any]]:
        """从 SQLite 获取表列表"""
        import sqlite3

        from backend.src.shared.core.config import settings

        db_path = settings.DB_DIR / "unified.db"
        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")
        rows = cursor.fetchall()
        conn.close()

        return [
            {"tableName": row["name"], "tableComment": row["name"], "engine": "SQLite", "createTime": ""}
            for row in rows
        ]

    def _get_columns_from_db(self, table_name: str) -> list[dict[str, Any]]:
        """从 SQLite 获取字段列表"""
        import sqlite3

        from backend.src.shared.core.config import settings

        db_path = settings.DB_DIR / "unified.db"
        conn = sqlite3.connect(str(db_path))
        cursor = conn.cursor()
        safe_table = safe_identifier(table_name)
        cursor.execute(f"PRAGMA table_info('{safe_table}')")
        rows = cursor.fetchall()
        conn.close()

        columns = []
        for row in rows:
            cid, name, col_type, notnull, default, is_pk = row
            columns.append(
                {
                    "columnName": name,
                    "columnComment": name,
                    "columnType": col_type,
                    "columnKey": "PRI" if is_pk else "",
                    "isNullable": not bool(notnull),
                    "isPk": bool(is_pk),
                }
            )
        return columns

    def create_table(self, table_name: str, table_comment: str, columns: list[dict[str, Any]]) -> None:
        """创建表"""
        if not columns:
            raise ValueError("至少需要一个字段")

        col_defs = []
        for col in columns:
            col_name = col.get("columnName", col.get("column_name", ""))
            col_type = col.get("columnType", col.get("column_type", "TEXT"))
            is_pk = col.get("isPk", col.get("is_pk", False))
            is_nullable = col.get("isNullable", col.get("is_nullable", True))
            not_null = " NOT NULL" if not is_nullable else ""
            pk = " PRIMARY KEY" if is_pk else ""
            col_defs.append(f"{col_name} {col_type}{not_null}{pk}")

        if not any("PRIMARY KEY" in d for d in col_defs):
            col_defs.insert(0, "id TEXT PRIMARY KEY")

        col_sql = ",\n    ".join(col_defs)
        ddl = f"CREATE TABLE IF NOT EXISTS {table_name} (\n    {col_sql}\n);"
        self.execute_ddl(ddl)

    def execute_ddl(self, ddl: str) -> None:
        """执行 DDL 语句"""
        import sqlite3

        from backend.src.shared.core.config import settings

        db_path = settings.DB_DIR / "unified.db"
        conn = sqlite3.connect(str(db_path))
        conn.execute(ddl)
        conn.commit()
        conn.close()
