"""调度器上下文 - 基础设施层"""

import json
import logging
import sqlite3
from datetime import datetime
from pathlib import Path

from ..domain.entities import (
    ScheduledTask,
    TaskLog,
    TaskLogRepository,
    TaskRepository,
)

logger = logging.getLogger(__name__)


class SQLiteTaskRepository(TaskRepository):
    """SQLite 任务仓储"""

    def __init__(self, db_path: str | None = None):
        if db_path is None:
            from backend.core.config import settings

            db_path = settings.DB_DIR_SCHEDULER / "scheduler.db"
        self.db_path = str(db_path)
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        """获取数据库连接（线程安全：WAL + busy_timeout）。"""
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=30000")
        return conn

    def _init_db(self) -> None:
        """初始化数据库表"""
        conn = self._get_connection()
        try:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS scheduled_tasks (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    func_name TEXT NOT NULL,
                    cron_expression TEXT NOT NULL,
                    args TEXT,
                    kwargs TEXT,
                    enabled INTEGER DEFAULT 1,
                    max_instances INTEGER DEFAULT 1,
                    misfire_grace_time INTEGER,
                    next_run_time TEXT,
                    last_run_time TEXT,
                    status TEXT DEFAULT 'pending',
                    description TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)
            conn.commit()
        finally:
            conn.close()

    def save(self, task: ScheduledTask) -> ScheduledTask:
        """保存任务"""
        conn = self._get_connection()
        try:
            task.updated_at = datetime.now().isoformat()

            conn.execute(
                """
                INSERT OR REPLACE INTO scheduled_tasks
                (id, name, func_name, cron_expression, args, kwargs, enabled, max_instances,
                 misfire_grace_time, next_run_time, last_run_time, status, description,
                 created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    task.id,
                    task.name,
                    task.func_name,
                    task.cron_expression,
                    task.args,
                    json.dumps(task.kwargs) if task.kwargs else None,
                    1 if task.enabled else 0,
                    task.max_instances,
                    task.misfire_grace_time,
                    task.next_run_time,
                    task.last_run_time,
                    task.status.value if hasattr(task.status, "value") else task.status,
                    task.description,
                    task.created_at,
                    task.updated_at,
                ),
            )
            conn.commit()
            return task
        finally:
            conn.close()

    def get_by_id(self, task_id: str) -> ScheduledTask | None:
        """根据 ID 获取任务"""
        conn = self._get_connection()
        try:
            row = conn.execute("SELECT * FROM scheduled_tasks WHERE id = ?", (task_id,)).fetchone()

            if not row:
                return None

            return self._row_to_task(row)
        finally:
            conn.close()

    def list_all(self) -> list[ScheduledTask]:
        """列出所有任务"""
        conn = self._get_connection()
        try:
            rows = conn.execute("SELECT * FROM scheduled_tasks ORDER BY created_at DESC").fetchall()

            return [self._row_to_task(row) for row in rows]
        finally:
            conn.close()

    def delete(self, task_id: str) -> bool:
        """删除任务"""
        conn = self._get_connection()
        try:
            cursor = conn.execute("DELETE FROM scheduled_tasks WHERE id = ?", (task_id,))
            conn.commit()
            return cursor.rowcount > 0
        finally:
            conn.close()

    def _row_to_task(self, row: sqlite3.Row) -> ScheduledTask:
        """将数据库行转换为任务实体"""
        kwargs = None
        if row["kwargs"]:
            try:
                kwargs = json.loads(row["kwargs"])
            except json.JSONDecodeError:
                kwargs = {}

        return ScheduledTask(
            id=row["id"],
            name=row["name"],
            func_name=row["func_name"],
            cron_expression=row["cron_expression"],
            args=row["args"],
            kwargs=kwargs,
            enabled=bool(row["enabled"]),
            max_instances=row["max_instances"],
            misfire_grace_time=row["misfire_grace_time"],
            next_run_time=row["next_run_time"],
            last_run_time=row["last_run_time"],
            status=row["status"],
            description=row["description"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )


class InMemoryTaskLogRepository(TaskLogRepository):
    """内存任务日志仓储（生产环境应使用数据库）"""

    def __init__(self):
        self._logs: list[TaskLog] = []
        self._max_logs = 1000

    def save(self, log: TaskLog) -> TaskLog:
        """保存日志"""
        self._logs.insert(0, log)

        # 限制日志数量
        if len(self._logs) > self._max_logs:
            self._logs = self._logs[: self._max_logs]

        return log

    def get_by_task_id(self, task_id: str, limit: int = 50, offset: int = 0) -> list[TaskLog]:
        """根据任务 ID 获取日志"""
        filtered = [log for log in self._logs if log.task_id == task_id]
        return filtered[offset : offset + limit]

    def get_recent(self, limit: int = 100) -> list[TaskLog]:
        """获取最近的日志"""
        return self._logs[:limit]
