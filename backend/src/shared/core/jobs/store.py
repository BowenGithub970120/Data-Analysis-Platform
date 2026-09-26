"""worker_jobs 持久化 job 表（J02+J02b/J03）—— 唯一实现。

## 定位

J 线（三进程拆分）的 job 层：生产者把任务写进 ``worker_jobs`` 表（幂等），
消费者（进程内后台线程 **或** 独立 worker 进程，由 ``JOB_BACKEND`` 开关二选一）
以**原子认领**取出执行。表结构由 migration
``backend/src/db/migrations/scheduler/scheduler/0002_worker_jobs.sql`` 管理 ——
本模块**绝不建表**（建表权已收归 migrations/，ADR-036）。

## 幂等（J02b，P0）

``idempotency_key`` 有 UNIQUE 索引。``enqueue`` 用 ``INSERT ... ON CONFLICT DO NOTHING``
语义：同键重复投递返回**同一条既有任务**，绝不产生第二行。键的生成约定：
调用方不传时用 ``job_type + payload 的 sha256[:16]``（同一任务内容自然去重）；
需要"每次都算新任务"的场景调用方自己传 uuid。

## 原子认领（防重复执行）

``claim_next`` 在单个 ``BEGIN IMMEDIATE`` 事务里完成 SELECT + UPDATE：
SQLite 单写者锁保证两个消费者（进程内线程 / worker 进程）**不可能**认领到同一行。

## 崩溃恢复

worker 认领后崩溃 → 任务卡在 claimed。``recover_stale`` 把超过阈值的 claimed
行放回 pending（attempts + 1）；超过 ``max_attempts`` 的置为 failed。
由消费者循环每次轮询前顺带调用。
"""

from __future__ import annotations

import hashlib
import json
import logging
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from backend.src.shared.core.paths import DATA_DIR

logger = logging.getLogger(__name__)

#: worker_jobs 所在库（与 migration 0002 的宿主一致）
JOBS_DB_PATH = DATA_DIR / "scheduler" / "scheduler.db"
TABLE = "worker_jobs"

STATUS_PENDING = "pending"
STATUS_CLAIMED = "claimed"
STATUS_DONE = "done"
STATUS_FAILED = "failed"
_VALID_STATUS = {STATUS_PENDING, STATUS_CLAIMED, STATUS_DONE, STATUS_FAILED}

_STALE_AFTER = timedelta(minutes=10)


class JobsError(RuntimeError):
    """job 表未初始化（migration 未应用）等致命用法错误。"""


@dataclass
class Job:
    id: int
    job_type: str
    payload: dict
    idempotency_key: str
    attempts: int
    max_attempts: int


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def default_idempotency_key(job_type: str, payload: dict) -> str:
    """同内容同键（自然去重）。需要"每次都算新"的场景请显式传键。"""
    body = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return f"{job_type}:{hashlib.sha256(body.encode('utf-8')).hexdigest()[:16]}"


def _connect(db_path: Path | None = None) -> sqlite3.Connection:
    p = db_path or JOBS_DB_PATH
    if not p.exists():
        raise JobsError(f"job 库不存在：{p} —— 请先应用 migration：python backend/scripts/migrate.py --apply --db {p}")
    conn = sqlite3.connect(p, timeout=30, isolation_level=None)  # 显式事务（同 runner 契约）
    conn.execute("PRAGMA busy_timeout=30000")
    return conn


def _table_exists(conn: sqlite3.Connection) -> bool:
    row = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (TABLE,)).fetchone()
    return bool(row)


def enqueue(
    job_type: str,
    payload: dict | None = None,
    *,
    idempotency_key: str | None = None,
    priority: int = 5,
    max_attempts: int = 3,
    db_path: Path | None = None,
) -> tuple[int, bool]:
    """投递任务。返回 ``(job_id, created)`` —— 已存在同键任务时 ``created=False``。

    幂等保证（J02b）：UNIQUE(idempotency_key) + INSERT OR IGNORE，同键永不产生第二行。
    """
    if not job_type or not job_type.strip():
        raise ValueError("job_type 不能为空")
    payload = payload or {}
    key = idempotency_key or default_idempotency_key(job_type, payload)
    now = _now()
    conn = _connect(db_path)
    try:
        if not _table_exists(conn):
            raise JobsError(
                f"{TABLE} 表不存在 —— migration 0002 未应用。"
                f"执行：python backend/scripts/migrate.py --apply --db {JOBS_DB_PATH}"
            )
        cur = conn.execute(
            f"INSERT INTO {TABLE} "
            "(idempotency_key, job_type, payload, status, priority, max_attempts, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(idempotency_key) DO NOTHING",
            (key, job_type, json.dumps(payload, ensure_ascii=False), STATUS_PENDING, priority, max_attempts, now, now),
        )
        if cur.rowcount == 0:  # 已有同键任务
            row = conn.execute(f"SELECT id FROM {TABLE} WHERE idempotency_key=?", (key,)).fetchone()
            return int(row[0]), False
        return int(cur.lastrowid), True
    finally:
        conn.close()


def claim_next(worker_id: str, *, job_types: list[str] | None = None, db_path: Path | None = None) -> Job | None:
    """原子认领一条 pending 任务（两个消费者不可能拿到同一行）。

    BEGIN IMMEDIATE 全程持写锁：SELECT → UPDATE status=claimed → COMMIT。
    """
    conn = _connect(db_path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        try:
            if job_types:
                marks = ",".join("?" for _ in job_types)
                row = conn.execute(
                    f"SELECT id, job_type, payload, idempotency_key, attempts, max_attempts "
                    f"FROM {TABLE} WHERE status=? AND job_type IN ({marks}) "
                    f"ORDER BY priority, created_at LIMIT 1",
                    (STATUS_PENDING, *job_types),
                ).fetchone()
            else:
                row = conn.execute(
                    f"SELECT id, job_type, payload, idempotency_key, attempts, max_attempts "
                    f"FROM {TABLE} WHERE status=? "
                    f"ORDER BY priority, created_at LIMIT 1",
                    (STATUS_PENDING,),
                ).fetchone()
            if row is None:
                conn.execute("COMMIT")
                return None
            job_id = int(row[0])
            conn.execute(
                f"UPDATE {TABLE} SET status=?, claimed_by=?, claimed_at=?, "
                f"attempts=attempts+1, updated_at=? WHERE id=?",
                (STATUS_CLAIMED, worker_id, _now(), _now(), job_id),
            )
            conn.execute("COMMIT")
            return Job(
                id=job_id,
                job_type=row[1],
                payload=json.loads(row[2] or "{}"),
                idempotency_key=row[3],
                attempts=int(row[4]) + 1,
                max_attempts=int(row[5]),
            )
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
    finally:
        conn.close()


def finish(job_id: int, result: str = "", *, db_path: Path | None = None) -> None:
    conn = _connect(db_path)
    try:
        conn.execute(
            f"UPDATE {TABLE} SET status=?, result=?, finished_at=?, updated_at=? WHERE id=?",
            (STATUS_DONE, result, _now(), _now(), job_id),
        )
    finally:
        conn.close()


def fail(job_id: int, error: str, *, retry: bool = True, db_path: Path | None = None) -> bool:
    """标记失败。``retry=True`` 且未超 max_attempts → 放回 pending；否则置 failed。

    返回是否还会重试。
    """
    conn = _connect(db_path)
    try:
        row = conn.execute(f"SELECT attempts, max_attempts FROM {TABLE} WHERE id=?", (job_id,)).fetchone()
        if row is None:
            return False
        attempts, max_attempts = int(row[0]), int(row[1])
        will_retry = retry and attempts < max_attempts
        new_status = STATUS_PENDING if will_retry else STATUS_FAILED
        conn.execute(
            f"UPDATE {TABLE} SET status=?, error=?, updated_at=? WHERE id=?",
            (new_status, error[:2000], _now(), job_id),
        )
        return will_retry
    finally:
        conn.close()


def recover_stale(*, older_than: timedelta = _STALE_AFTER, db_path: Path | None = None) -> int:
    """把认领后超时未完成的 claimed 行放回 pending（worker 崩溃恢复）。

    返回恢复的行数。超过 max_attempts 的直接置 failed（防无限重试）。
    """
    cutoff = (datetime.now(timezone.utc) - older_than).isoformat(timespec="seconds")
    conn = _connect(db_path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        try:
            cur = conn.execute(
                f"UPDATE {TABLE} SET status=CASE WHEN attempts >= max_attempts "
                f"THEN '{STATUS_FAILED}' ELSE '{STATUS_PENDING}' END, "
                f"error=COALESCE(error,'') || ' [stale-recovered]', updated_at=? "
                f"WHERE status=? AND claimed_at < ?",
                (_now(), STATUS_CLAIMED, cutoff),
            )
            conn.execute("COMMIT")
            return int(cur.rowcount)
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
    finally:
        conn.close()


def stats(*, db_path: Path | None = None) -> dict[str, int]:
    """各状态行数（/health 与运维查看用）。"""
    conn = _connect(db_path)
    try:
        if not _table_exists(conn):
            return {}
        rows = conn.execute(f"SELECT status, COUNT(*) FROM {TABLE} GROUP BY status").fetchall()
        return {status: int(n) for status, n in rows}
    finally:
        conn.close()
