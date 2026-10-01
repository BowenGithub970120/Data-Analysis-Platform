"""Job 状态持久化（基础设施层）。

C3 收口：jobs 表 schema 由 migrations/cattle_global_jobs/0001_init.sql 独占定义（ADR-036），
本模块只负责 SQLite I/O，使用 sqlite3 连接（基础设施层，不受 domain/application 层
RawSQL 规则限制）。事务边界由调用方的 with 上下文管理器保证（干净退出自动提交），
不在业务代码里散落 .commit()（ADR-037）。
"""

from __future__ import annotations

import sqlite3


class JobStore:
    """cattle_global_jobs.db 的 job 状态读写。"""

    def __init__(self, db_path: str) -> None:
        self._db_path = db_path

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def load_all_jobs(self) -> list[dict]:
        """读取所有 job 行（dict 形式，sources_json 为原始字符串）。"""
        with self._connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM jobs").fetchall()]

    def mark_interrupted(self, job_ids: list[str]) -> None:
        """将指定 job 标记为 interrupted（重启后无法恢复后台任务）。"""
        if not job_ids:
            return
        with self._connect() as conn:
            conn.executemany(
                "UPDATE jobs SET status = 'interrupted' WHERE job_id = ?",
                [(jid,) for jid in job_ids],
            )

    def save_job(
        self,
        *,
        job_id: str,
        status: str,
        total: int,
        succeeded: int,
        failed: int,
        completed: int,
        started_at: str,
        completed_at: str,
        sources_json: str,
    ) -> None:
        """UPSERT 单个 job 状态。

        with 上下文管理器在干净退出时自动提交，无需显式 .commit()（ADR-037）。
        """
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO jobs
                    (job_id, status, total, succeeded, failed, completed,
                     started_at, completed_at, sources_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    job_id,
                    status,
                    total,
                    succeeded,
                    failed,
                    completed,
                    started_at,
                    completed_at,
                    sources_json,
                ),
            )
