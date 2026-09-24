"""{{ module_name }} 上下文 - 仓储实现"""

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.src.shared.core.config import settings

from ..domain.entities import {{ class_name }}
from ..domain.repositories import {{ class_name }}Repository


class SQLite{{ class_name }}Repository({{ class_name }}Repository):
    """{{ table_comment }} SQLite 仓储实现"""

    _DB_DIR = Path(settings.DB_DIR)

    def __init__(self) -> None:
        db_path = self._DB_DIR / "{{ module_name }}.db"
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        """初始化数据库"""
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS {{ table_name }} (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        self._conn.commit()

    def _row_to_entity(self, row: sqlite3.Row) -> {{ class_name }}:
        return {{ class_name }}(
            id=row["id"],
            name=row["name"],
            description=row["description"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    def get_by_id(self, {{ class_name|lower }}_id: str) -> {{ class_name }} | None:
        cursor = self._conn.cursor()
        cursor.execute("SELECT * FROM {{ table_name }} WHERE id = ?", ({{ class_name|lower }}_id,))
        row = cursor.fetchone()
        return self._row_to_entity(row) if row else None

    def list_items(
        self,
        keyword: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[{{ class_name }}], int]:
        cursor = self._conn.cursor()
        where = ""
        params: tuple = ()
        if keyword:
            where = "WHERE name LIKE ?"
            params = (f"%{keyword}%",)

        cursor.execute(f"SELECT COUNT(*) FROM {{ table_name }} {where}", params)
        total = cursor.fetchone()[0]

        offset = (page - 1) * page_size
        cursor.execute(
            f"SELECT * FROM {{ table_name }} {where} ORDER BY updated_at DESC LIMIT ? OFFSET ?",
            (*params, page_size, offset),
        )
        rows = cursor.fetchall()
        return [self._row_to_entity(r) for r in rows], total

    def create(self, {{ class_name|lower }}: {{ class_name }}) -> str:
        cursor = self._conn.cursor()
        now = datetime.now(timezone.utc).isoformat()
        cursor.execute(
            """INSERT INTO {{ table_name }} (id, name, description, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?)""",
            ({{ class_name|lower }}.id, {{ class_name|lower }}.name, {{ class_name|lower }}.description,
             {{ class_name|lower }}.created_at.isoformat(), now),
        )
        self._conn.commit()
        return {{ class_name|lower }}.id

    def update(self, {{ class_name|lower }}_id: str, data: dict[str, Any]) -> None:
        fields = []
        values: list[Any] = []
        for key, value in data.items():
            fields.append(f"{key} = ?")
            values.append(value)
        if not fields:
            return
        values.append({{ class_name|lower }}_id)
        self._conn.execute(
            f"UPDATE {{ table_name }} SET {', '.join(fields)} WHERE id = ?",
            tuple(values),
        )
        self._conn.commit()

    def delete(self, {{ class_name|lower }}_id: str) -> None:
        self._conn.execute("DELETE FROM {{ table_name }} WHERE id = ?", ({{ class_name|lower }}_id,))
        self._conn.commit()
