"""数据中心上下文 - 仓储实现"""

import ast
import sqlite3
from datetime import datetime


def _safe_deserialize(value: str | None):
    """安全反序列化存储的字符串（Python repr / JSON 兼容）。"""
    if not value:
        return {} if isinstance(value, str) or value is None else []
    try:
        return ast.literal_eval(value)
    except (ValueError, SyntaxError):
        import json as _json

        try:
            return _json.loads(value)
        except (_json.JSONDecodeError, TypeError):
            return {} if isinstance(value, str) else []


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

from ..domain.entities import DataSource, DataSourceType, DataSyncTask, DataTable, SyncStatus, TableStatus
from ..domain.repositories import (
    DataSourceRepository,
    DataSyncTaskRepository,
    DataTableRepository,
)


class SQLiteDataSourceRepository(DataSourceRepository):
    """数据源 SQLite 仓储实现"""

    _DB_DIR = Path(settings.DB_DIR)

    def __init__(self) -> None:
        self._conn = sqlite3.connect(self._DB_DIR / "datacenter.db", check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        """初始化数据库"""
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS data_sources (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                type TEXT NOT NULL,
                config TEXT,
                description TEXT,
                ownerId TEXT NOT NULL,
                isActive INTEGER DEFAULT 1,
                lastSyncTime TEXT,
                createTime TEXT NOT NULL,
                updateTime TEXT NOT NULL
            )
        """)
        self._conn.execute("CREATE INDEX IF NOT EXISTS idx_sources_owner ON data_sources(ownerId)")
        self._conn.execute("CREATE INDEX IF NOT EXISTS idx_sources_name ON data_sources(name)")
        self._conn.commit()

    def _row_to_entity(self, row: sqlite3.Row) -> DataSource:
        """将数据库行转换为实体"""
        return DataSource(
            id=row["id"],
            name=row["name"],
            type=row["type"],
            config=_safe_deserialize(row["config"]),
            description=row["description"] or "",
            owner_id=row["ownerId"],
            is_active=bool(row["isActive"]),
            last_sync_time=_safe_fromisoformat(row["lastSyncTime"]) if row["lastSyncTime"] else None,
            create_time=_safe_fromisoformat(row["createTime"]),
            update_time=_safe_fromisoformat(row["updateTime"]),
        )

    def list_sources(
        self,
        owner_id: str,
        is_admin: bool,
        keyword: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[DataSource], int]:
        """获取数据源列表"""
        offset = (page - 1) * page_size

        if is_admin:
            where_clause = ""
            params: tuple = ()
            if keyword:
                where_clause = "WHERE name LIKE ? OR description LIKE ?"
                params = (f"%{keyword}%", f"%{keyword}%")
        else:
            where_clause = "WHERE ownerId = ?"
            params = (owner_id,)
            if keyword:
                where_clause += " AND (name LIKE ? OR description LIKE ?)"
                params = (owner_id, f"%{keyword}%", f"%{keyword}%")

        cursor = self._conn.cursor()
        cursor.execute(f"SELECT COUNT(*) FROM data_sources {where_clause}", params)
        total = cursor.fetchone()[0]

        cursor.execute(
            f"""
            SELECT * FROM data_sources
            {where_clause}
            ORDER BY updateTime DESC
            LIMIT ? OFFSET ?
            """,
            (*params, page_size, offset),
        )
        rows = cursor.fetchall()

        sources = [self._row_to_entity(row) for row in rows]
        return sources, total

    def get_source(self, source_id: str) -> DataSource | None:
        """获取单个数据源"""
        cursor = self._conn.cursor()
        cursor.execute("SELECT * FROM data_sources WHERE id = ?", (source_id,))
        row = cursor.fetchone()
        return self._row_to_entity(row) if row else None

    def get_source_by_name(self, name: str, owner_id: str) -> DataSource | None:
        """根据名称获取数据源"""
        cursor = self._conn.cursor()
        cursor.execute(
            "SELECT * FROM data_sources WHERE name = ? AND ownerId = ?",
            (name, owner_id),
        )
        row = cursor.fetchone()
        return self._row_to_entity(row) if row else None

    def create_source(self, source: DataSource) -> str:
        """创建数据源"""
        cursor = self._conn.cursor()
        cursor.execute(
            """
            INSERT INTO data_sources (id, name, type, config, description, ownerId, isActive, lastSyncTime, createTime, updateTime)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                source.id,
                source.name,
                source.type.value if isinstance(source.type, DataSourceType) else source.type,
                str(source.config),
                source.description,
                source.owner_id,
                1 if source.is_active else 0,
                source.last_sync_time.isoformat() if source.last_sync_time else None,
                source.create_time.isoformat(),
                source.update_time.isoformat(),
            ),
        )
        self._conn.commit()
        return source.id

    def update_source(self, source_id: str, data: dict[str, Any]) -> None:
        """更新数据源"""
        set_clauses = []
        params = []

        field_map = {
            "name": "name",
            "type": "type",
            "config": "config",
            "description": "description",
            "isActive": "isActive",
            "lastSyncTime": "lastSyncTime",
        }

        for key, value in data.items():
            db_key = field_map.get(key, key)
            set_clauses.append(f"{db_key} = ?")
            if key == "config" and isinstance(value, dict):
                params.append(str(value))
            elif key == "isActive":
                params.append(1 if value else 0)
            elif key == "type" and isinstance(value, DataSourceType):
                params.append(value.value)
            else:
                params.append(value)

        set_clauses.append("updateTime = ?")
        params.append(datetime.now().isoformat())

        params.append(source_id)

        self._conn.execute(
            f"UPDATE data_sources SET {', '.join(set_clauses)} WHERE id = ?",
            params,
        )
        self._conn.commit()

    def delete_source(self, source_id: str) -> None:
        """删除数据源"""
        cursor = self._conn.cursor()
        cursor.execute("DELETE FROM data_sources WHERE id = ?", (source_id,))
        self._conn.commit()

    def count_by_owner(self, owner_id: str) -> int:
        """统计用户的数据源数量"""
        cursor = self._conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM data_sources WHERE ownerId = ?", (owner_id,))
        return cursor.fetchone()[0]


class SQLiteDataTableRepository(DataTableRepository):
    """数据表 SQLite 仓储实现"""

    _DB_DIR = Path(settings.DB_DIR)

    def __init__(self) -> None:
        self._conn = sqlite3.connect(self._DB_DIR / "datacenter.db", check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        """初始化数据库"""
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS data_tables (
                id TEXT PRIMARY KEY,
                sourceId TEXT NOT NULL,
                name TEXT NOT NULL,
                schemaName TEXT,
                columns TEXT,
                rowCount INTEGER DEFAULT 0,
                sizeBytes INTEGER DEFAULT 0,
                status TEXT DEFAULT 'active',
                lastAnalyzed TEXT,
                createTime TEXT NOT NULL,
                updateTime TEXT NOT NULL
            )
        """)
        self._conn.execute("CREATE INDEX IF NOT EXISTS idx_tables_source ON data_tables(sourceId)")
        self._conn.commit()

    def _row_to_entity(self, row: sqlite3.Row) -> DataTable:
        """将数据库行转换为实体"""
        return DataTable(
            id=row["id"],
            source_id=row["sourceId"],
            name=row["name"],
            schema_name=row["schemaName"] or "",
            columns=_safe_deserialize(row["columns"]),
            row_count=row["rowCount"],
            size_bytes=row["sizeBytes"],
            status=row["status"],
            last_analyzed=_safe_fromisoformat(row["lastAnalyzed"]) if row["lastAnalyzed"] else None,
            create_time=_safe_fromisoformat(row["createTime"]),
            update_time=_safe_fromisoformat(row["updateTime"]),
        )

    def list_tables(
        self,
        source_id: str,
        keyword: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[DataTable], int]:
        """获取数据表列表"""
        offset = (page - 1) * page_size

        where_clause = "WHERE sourceId = ?"
        params: tuple = (source_id,)
        if keyword:
            where_clause += " AND name LIKE ?"
            params = (source_id, f"%{keyword}%")

        cursor = self._conn.cursor()
        cursor.execute(f"SELECT COUNT(*) FROM data_tables {where_clause}", params)
        total = cursor.fetchone()[0]

        cursor.execute(
            f"""
            SELECT * FROM data_tables
            {where_clause}
            ORDER BY updateTime DESC
            LIMIT ? OFFSET ?
            """,
            (*params, page_size, offset),
        )
        rows = cursor.fetchall()

        tables = [self._row_to_entity(row) for row in rows]
        return tables, total

    def get_table(self, table_id: str) -> DataTable | None:
        """获取单个数据表"""
        cursor = self._conn.cursor()
        cursor.execute("SELECT * FROM data_tables WHERE id = ?", (table_id,))
        row = cursor.fetchone()
        return self._row_to_entity(row) if row else None

    def get_table_by_name(self, source_id: str, table_name: str) -> DataTable | None:
        """根据表名获取数据表"""
        cursor = self._conn.cursor()
        cursor.execute(
            "SELECT * FROM data_tables WHERE sourceId = ? AND name = ?",
            (source_id, table_name),
        )
        row = cursor.fetchone()
        return self._row_to_entity(row) if row else None

    def create_table(self, table: DataTable) -> str:
        """创建数据表记录"""
        cursor = self._conn.cursor()
        cursor.execute(
            """
            INSERT INTO data_tables (id, sourceId, name, schemaName, columns, rowCount, sizeBytes, status, lastAnalyzed, createTime, updateTime)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                table.id,
                table.source_id,
                table.name,
                table.schema_name,
                str(table.columns),
                table.row_count,
                table.size_bytes,
                table.status.value if isinstance(table.status, TableStatus) else table.status,
                table.last_analyzed.isoformat() if table.last_analyzed else None,
                table.create_time.isoformat(),
                table.update_time.isoformat(),
            ),
        )
        self._conn.commit()
        return table.id

    def update_table(self, table_id: str, data: dict[str, Any]) -> None:
        """更新数据表"""
        set_clauses = []
        params = []

        field_map = {
            "columns": "columns",
            "rowCount": "rowCount",
            "sizeBytes": "sizeBytes",
            "status": "status",
            "lastAnalyzed": "lastAnalyzed",
        }

        for key, value in data.items():
            db_key = field_map.get(key, key)
            set_clauses.append(f"{db_key} = ?")
            if key == "columns" and isinstance(value, list):
                params.append(str(value))
            elif key == "status" and isinstance(value, TableStatus):
                params.append(value.value)
            else:
                params.append(value)

        set_clauses.append("updateTime = ?")
        params.append(datetime.now().isoformat())

        params.append(table_id)

        self._conn.execute(
            f"UPDATE data_tables SET {', '.join(set_clauses)} WHERE id = ?",
            params,
        )
        self._conn.commit()

    def delete_table(self, table_id: str) -> None:
        """删除数据表记录"""
        cursor = self._conn.cursor()
        cursor.execute("DELETE FROM data_tables WHERE id = ?", (table_id,))
        self._conn.commit()

    def delete_by_source(self, source_id: str) -> None:
        """删除数据源的所有表记录"""
        cursor = self._conn.cursor()
        cursor.execute("DELETE FROM data_tables WHERE sourceId = ?", (source_id,))
        self._conn.commit()


class SQLiteDataSyncTaskRepository(DataSyncTaskRepository):
    """同步任务 SQLite 仓储实现"""

    _DB_DIR = Path(settings.DB_DIR)

    def __init__(self) -> None:
        self._conn = sqlite3.connect(self._DB_DIR / "datacenter.db", check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        """初始化数据库"""
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS data_sync_tasks (
                id TEXT PRIMARY KEY,
                sourceId TEXT NOT NULL,
                tableName TEXT NOT NULL,
                syncConfig TEXT,
                status TEXT DEFAULT 'pending',
                recordsSynced INTEGER DEFAULT 0,
                errorMessage TEXT,
                startTime TEXT,
                endTime TEXT,
                createTime TEXT NOT NULL,
                updateTime TEXT NOT NULL
            )
        """)
        self._conn.execute("CREATE INDEX IF NOT EXISTS idx_tasks_source ON data_sync_tasks(sourceId)")
        self._conn.execute("CREATE INDEX IF NOT EXISTS idx_tasks_status ON data_sync_tasks(status)")
        self._conn.commit()

    def _row_to_entity(self, row: sqlite3.Row) -> DataSyncTask:
        """将数据库行转换为实体"""
        return DataSyncTask(
            id=row["id"],
            source_id=row["sourceId"],
            table_name=row["tableName"],
            sync_config=_safe_deserialize(row["syncConfig"]),
            status=row["status"],
            records_synced=row["recordsSynced"],
            error_message=row["errorMessage"] or "",
            start_time=_safe_fromisoformat(row["startTime"]) if row["startTime"] else None,
            end_time=_safe_fromisoformat(row["endTime"]) if row["endTime"] else None,
            create_time=_safe_fromisoformat(row["createTime"]),
            update_time=_safe_fromisoformat(row["updateTime"]),
        )

    def list_tasks(
        self,
        source_id: str | None = None,
        status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[DataSyncTask], int]:
        """获取同步任务列表"""
        offset = (page - 1) * page_size

        where_parts = []
        params: list = []

        if source_id:
            where_parts.append("sourceId = ?")
            params.append(source_id)
        if status:
            where_parts.append("status = ?")
            params.append(status)

        where_clause = "WHERE " + " AND ".join(where_parts) if where_parts else ""

        cursor = self._conn.cursor()
        count_query = f"SELECT COUNT(*) FROM data_sync_tasks {where_clause}"
        cursor.execute(count_query, tuple(params))
        total = cursor.fetchone()[0]

        query = f"""
            SELECT * FROM data_sync_tasks
            {where_clause}
            ORDER BY updateTime DESC
            LIMIT ? OFFSET ?
        """
        cursor.execute(query, (*params, page_size, offset))
        rows = cursor.fetchall()

        tasks = [self._row_to_entity(row) for row in rows]
        return tasks, total

    def get_task(self, task_id: str) -> DataSyncTask | None:
        """获取单个同步任务"""
        cursor = self._conn.cursor()
        cursor.execute("SELECT * FROM data_sync_tasks WHERE id = ?", (task_id,))
        row = cursor.fetchone()
        return self._row_to_entity(row) if row else None

    def create_task(self, task: DataSyncTask) -> str:
        """创建同步任务"""
        cursor = self._conn.cursor()
        cursor.execute(
            """
            INSERT INTO data_sync_tasks (id, sourceId, tableName, syncConfig, status, recordsSynced, errorMessage, startTime, endTime, createTime, updateTime)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                task.id,
                task.source_id,
                task.table_name,
                str(task.sync_config),
                task.status.value if isinstance(task.status, SyncStatus) else task.status,
                task.records_synced,
                task.error_message,
                task.start_time.isoformat() if task.start_time else None,
                task.end_time.isoformat() if task.end_time else None,
                task.create_time.isoformat(),
                task.update_time.isoformat(),
            ),
        )
        self._conn.commit()
        return task.id

    def update_task(self, task_id: str, data: dict[str, Any]) -> None:
        """更新同步任务"""
        set_clauses = []
        params = []

        field_map = {
            "status": "status",
            "recordsSynced": "recordsSynced",
            "errorMessage": "errorMessage",
            "startTime": "startTime",
            "endTime": "endTime",
        }

        for key, value in data.items():
            db_key = field_map.get(key, key)
            set_clauses.append(f"{db_key} = ?")
            if key == "syncConfig" and isinstance(value, dict):
                params.append(str(value))
            elif key == "status" and isinstance(value, SyncStatus):
                params.append(value.value)
            else:
                params.append(value)

        set_clauses.append("updateTime = ?")
        params.append(datetime.now().isoformat())

        params.append(task_id)

        self._conn.execute(
            f"UPDATE data_sync_tasks SET {', '.join(set_clauses)} WHERE id = ?",
            params,
        )
        self._conn.commit()

    def delete_task(self, task_id: str) -> None:
        """删除同步任务"""
        cursor = self._conn.cursor()
        cursor.execute("DELETE FROM data_sync_tasks WHERE id = ?", (task_id,))
        self._conn.commit()

    def get_running_tasks(self) -> list[DataSyncTask]:
        """获取正在运行的任务"""
        cursor = self._conn.cursor()
        cursor.execute(
            "SELECT * FROM data_sync_tasks WHERE status = ? ORDER BY createTime DESC",
            ("running",),
        )
        rows = cursor.fetchall()
        return [self._row_to_entity(row) for row in rows]

    def count_by_source(self, source_id: str) -> int:
        """统计数据源的同步任务数量"""
        cursor = self._conn.cursor()
        cursor.execute(
            "SELECT COUNT(*) FROM data_sync_tasks WHERE sourceId = ?",
            (source_id,),
        )
        return cursor.fetchone()[0]
