"""代码生成器上下文 - 仓储实现 (SQLite)"""

import json
import sqlite3
from datetime import datetime, timezone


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

from backend.src.shared.common.sql_helpers import safe_identifier, validate_where_clause
from backend.src.shared.core.config import settings

from ..domain.entities import ColumnConfig, GenConfig, GenHistory
from ..domain.repositories import GenConfigRepository, GenHistoryRepository


class SQLiteGenConfigRepository(GenConfigRepository):
    """生成配置 SQLite 仓储实现"""

    _DB_DIR = Path(settings.DB_DIR)

    def __init__(self) -> None:
        db_path = self._DB_DIR / "unified.db"
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        """初始化数据库"""
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS gen_configs (
                id TEXT PRIMARY KEY,
                table_name TEXT UNIQUE NOT NULL,
                table_comment TEXT DEFAULT '',
                class_name TEXT DEFAULT '',
                module_name TEXT DEFAULT '',
                business_name TEXT DEFAULT '',
                function_name TEXT DEFAULT '',
                author TEXT DEFAULT '',
                template_type TEXT DEFAULT 'fastapi',
                columns TEXT DEFAULT '[]',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        self._conn.commit()

    def _row_to_config(self, row: sqlite3.Row) -> GenConfig:
        """将数据库行转换为 GenConfig 实体"""
        columns_data = json.loads(row["columns"]) if row["columns"] else []
        columns = [ColumnConfig.from_dict(c) for c in columns_data]
        return GenConfig(
            id=row["id"],
            table_name=row["table_name"],
            table_comment=row["table_comment"],
            class_name=row["class_name"],
            module_name=row["module_name"],
            business_name=row["business_name"],
            function_name=row["function_name"],
            author=row["author"],
            template_type=row["template_type"],
            columns=columns,
            created_at=_safe_fromisoformat(row["created_at"]),
            updated_at=_safe_fromisoformat(row["updated_at"]),
        )

    def get_by_id(self, config_id: str) -> GenConfig | None:
        cursor = self._conn.cursor()
        cursor.execute("SELECT * FROM gen_configs WHERE id = ?", (config_id,))
        row = cursor.fetchone()
        return self._row_to_config(row) if row else None

    def get_by_table_name(self, table_name: str) -> GenConfig | None:
        cursor = self._conn.cursor()
        cursor.execute("SELECT * FROM gen_configs WHERE table_name = ?", (table_name,))
        row = cursor.fetchone()
        return self._row_to_config(row) if row else None

    def list_configs(
        self,
        keyword: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[GenConfig], int]:
        cursor = self._conn.cursor()
        where = ""
        params: tuple = ()
        if keyword:
            where = "WHERE table_name LIKE ? OR table_comment LIKE ?"
            params = (f"%{keyword}%", f"%{keyword}%")

        validate_where_clause(where)
        cursor.execute(f"SELECT COUNT(*) FROM gen_configs {where}", params)
        total = cursor.fetchone()[0]

        offset = (page - 1) * page_size
        cursor.execute(
            f"SELECT * FROM gen_configs {where} ORDER BY updated_at DESC LIMIT ? OFFSET ?",
            (*params, page_size, offset),
        )
        rows = cursor.fetchall()
        return [self._row_to_config(r) for r in rows], total

    def create(self, config: GenConfig) -> str:
        cursor = self._conn.cursor()
        now = datetime.now(timezone.utc).isoformat()
        cursor.execute(
            """INSERT INTO gen_configs
            (id, table_name, table_comment, class_name, module_name,
             business_name, function_name, author, template_type,
             columns, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                config.id,
                config.table_name,
                config.table_comment,
                config.class_name,
                config.module_name,
                config.business_name,
                config.function_name,
                config.author,
                config.template_type,
                json.dumps([c.to_dict() for c in config.columns]),
                config.created_at.isoformat(),
                now,
            ),
        )
        self._conn.commit()
        return config.id

    def update(self, config_id: str, data: dict[str, Any]) -> None:
        fields = []
        values: list[Any] = []
        for key, value in data.items():
            # snake_case to column name
            col = key
            if key in ("tableName", "table_name"):
                col = "table_name"
            elif key in ("tableComment", "table_comment"):
                col = "table_comment"
            elif key in ("className", "class_name"):
                col = "class_name"
            elif key in ("moduleName", "module_name"):
                col = "module_name"
            elif key in ("businessName", "business_name"):
                col = "business_name"
            elif key in ("functionName", "function_name"):
                col = "function_name"
            elif key in ("templateType", "template_type"):
                col = "template_type"
            elif key == "columns":
                if isinstance(value, list):
                    value = json.dumps([c.to_dict() if isinstance(c, ColumnConfig) else c for c in value])
                elif isinstance(value, str):
                    pass
            elif key in ("createdAt", "created_at"):
                col = "created_at"
            elif key in ("updatedAt", "updated_at"):
                col = "updated_at"

            fields.append(f"{safe_identifier(col)} = ?")
            values.append(value)

        if not fields:
            return

        values.append(config_id)
        self._conn.execute(
            f"UPDATE gen_configs SET {', '.join(fields)} WHERE id = ?",
            tuple(values),
        )
        self._conn.commit()

    def delete(self, config_id: str) -> None:
        self._conn.execute("DELETE FROM gen_configs WHERE id = ?", (config_id,))
        self._conn.commit()

    def exists_by_table_name(self, table_name: str) -> bool:
        cursor = self._conn.cursor()
        cursor.execute("SELECT 1 FROM gen_configs WHERE table_name = ?", (table_name,))
        return cursor.fetchone() is not None


class SQLiteGenHistoryRepository(GenHistoryRepository):
    """生成历史 SQLite 仓储实现"""

    _DB_DIR = Path(settings.DB_DIR)

    def __init__(self) -> None:
        db_path = self._DB_DIR / "unified.db"
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS gen_histories (
                id TEXT PRIMARY KEY,
                table_name TEXT NOT NULL,
                gen_type TEXT DEFAULT 'fastapi',
                file_list TEXT DEFAULT '[]',
                created_at TEXT NOT NULL
            )
        """)
        self._conn.commit()

    def _row_to_history(self, row: sqlite3.Row) -> GenHistory:
        file_list = json.loads(row["file_list"]) if row["file_list"] else []
        return GenHistory(
            id=row["id"],
            table_name=row["table_name"],
            gen_type=row["gen_type"],
            file_list=file_list,
            created_at=_safe_fromisoformat(row["created_at"]),
        )

    def get_by_id(self, history_id: str) -> GenHistory | None:
        cursor = self._conn.cursor()
        cursor.execute("SELECT * FROM gen_histories WHERE id = ?", (history_id,))
        row = cursor.fetchone()
        return self._row_to_history(row) if row else None

    def list_histories(
        self,
        table_name: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[GenHistory], int]:
        cursor = self._conn.cursor()
        where = ""
        params: tuple = ()
        if table_name:
            where = "WHERE table_name = ?"
            params = (table_name,)

        validate_where_clause(where)
        cursor.execute(f"SELECT COUNT(*) FROM gen_histories {where}", params)
        total = cursor.fetchone()[0]

        offset = (page - 1) * page_size
        cursor.execute(
            f"SELECT * FROM gen_histories {where} ORDER BY created_at DESC LIMIT ? OFFSET ?",
            (*params, page_size, offset),
        )
        rows = cursor.fetchall()
        return [self._row_to_history(r) for r in rows], total

    def create(self, history: GenHistory) -> str:
        cursor = self._conn.cursor()
        cursor.execute(
            """INSERT INTO gen_histories (id, table_name, gen_type, file_list, created_at)
            VALUES (?, ?, ?, ?, ?)""",
            (
                history.id,
                history.table_name,
                history.gen_type,
                json.dumps(history.file_list),
                history.created_at.isoformat(),
            ),
        )
        self._conn.commit()
        return history.id

    def delete_by_table_name(self, table_name: str) -> None:
        self._conn.execute("DELETE FROM gen_histories WHERE table_name = ?", (table_name,))
        self._conn.commit()
