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
import os
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from backend.src.shared.core.paths import DATA_DIR
from backend.src.shared.core.uow import SqliteUoW

# 队列深度指标（可选依赖：prometheus_client 缺失时静默降级，不让 job 层崩）。
try:  # pragma: no cover - 依赖缺失不属于业务路径
    from backend.src.shared.core.prometheus_metrics import JOBS_QUEUE_DEPTH
except Exception:  # noqa: BLE001
    JOBS_QUEUE_DEPTH = None  # type: ignore[assignment]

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

# C5：失败重试指数退避（秒）。失败后第 n 次重试等待 base * 2^(n-1)，封顶 max。
_BACKOFF_BASE_SECONDS = 5
_BACKOFF_MAX_SECONDS = 300


class JobsError(RuntimeError):
    """job 表未初始化（migration 未应用）等致命用法错误。"""


class JobQueueFull(RuntimeError):
    """C6：背压触发 —— 队列 pending 数达到 JOB_QUEUE_MAX（仅在该变量被设置时生效）。"""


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


def _backoff_at(attempts: int) -> str:
    """C5：第 n 次（已 +1）失败后的可重试时间戳。延迟 = base*2^(n-1)，封顶 max。"""
    delay = min(_BACKOFF_BASE_SECONDS * (2 ** max(attempts - 1, 0)), _BACKOFF_MAX_SECONDS)
    return (datetime.now(timezone.utc) + timedelta(seconds=delay)).isoformat(timespec="seconds")


def _stale_tiers() -> dict[str, timedelta]:
    """C7：按 job_type 分档的认领超时（分钟）。格式 ``type_a:30,type_b:60``（env JOB_STALE_TIERS）。"""
    raw = os.getenv("JOB_STALE_TIERS", "").strip()
    if not raw:
        return {}
    tiers: dict[str, timedelta] = {}
    for part in raw.split(","):
        if ":" not in part:
            continue
        name, mins = part.split(":", 1)
        name = name.strip()
        try:
            tiers[name] = timedelta(minutes=int(mins))
        except ValueError:
            continue
    return tiers


def _sync_queue_metric(db_path: Path | None = None) -> None:
    """C6：把 pending 数同步到 jobs_queue_depth 指标（依赖缺失/失败则静默忽略）。"""
    if JOBS_QUEUE_DEPTH is None:
        return
    try:
        JOBS_QUEUE_DEPTH.set(stats(db_path=db_path).get(STATUS_PENDING, 0))
    except Exception:  # noqa: BLE001 - 指标异常不得影响业务
        pass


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
        # C6：背压（opt-in）—— 仅当 JOB_QUEUE_MAX>0 时生效，避免影响存量调用方。
        max_q = int(os.getenv("JOB_QUEUE_MAX", "0") or 0)
        if max_q:
            pending = conn.execute(f"SELECT COUNT(*) FROM {TABLE} WHERE status=?", (STATUS_PENDING,)).fetchone()[0]
            if pending >= max_q:
                raise JobQueueFull(f"作业队列已满（pending={pending} >= JOB_QUEUE_MAX={max_q}）")
        cur = conn.execute(
            f"INSERT INTO {TABLE} "
            "(idempotency_key, job_type, payload, status, priority, max_attempts, next_attempt_at, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, NULL, ?, ?) "
            "ON CONFLICT(idempotency_key) DO NOTHING",
            (key, job_type, json.dumps(payload, ensure_ascii=False), STATUS_PENDING, priority, max_attempts, now, now),
        )
        if cur.rowcount == 0:  # 已有同键任务
            row = conn.execute(f"SELECT id FROM {TABLE} WHERE idempotency_key=?", (key,)).fetchone()
            return int(row[0]), False
        _sync_queue_metric(db_path)
        return int(cur.lastrowid), True
    finally:
        conn.close()


def claim_next(worker_id: str, *, job_types: list[str] | None = None, db_path: Path | None = None) -> Job | None:
    """原子认领一条 pending 任务（两个消费者不可能拿到同一行）。

    **H01 试点**：本函数（与 ``recover_stale``）是 UoW 的第一个真实使用者 ——
    多语句原子写走 ``SqliteUoW``（BEGIN IMMEDIATE 全程持写锁），
    不再手写 BEGIN/COMMIT/ROLLBACK（行为对拍：21 条既有测试原样通过）。
    """
    p = db_path or JOBS_DB_PATH
    with SqliteUoW(p) as uow:
        if job_types:
            marks = ",".join("?" for _ in job_types)
            row = uow.execute(
                f"SELECT id, job_type, payload, idempotency_key, attempts, max_attempts "
                f"FROM {TABLE} WHERE status=? AND job_type IN ({marks}) "
                f"AND (next_attempt_at IS NULL OR next_attempt_at <= ?) "
                f"ORDER BY priority, created_at LIMIT 1",
                (STATUS_PENDING, *job_types, _now()),
            ).fetchone()
        else:
            row = uow.execute(
                f"SELECT id, job_type, payload, idempotency_key, attempts, max_attempts "
                f"FROM {TABLE} WHERE status=? "
                f"AND (next_attempt_at IS NULL OR next_attempt_at <= ?) "
                f"ORDER BY priority, created_at LIMIT 1",
                (STATUS_PENDING, _now()),
            ).fetchone()
        if row is None:
            return None  # 正常离开 = COMMIT（空事务）
        job_id = int(row[0])
        uow.execute(
            f"UPDATE {TABLE} SET status=?, claimed_by=?, claimed_at=?, attempts=attempts+1, updated_at=? WHERE id=?",
            (STATUS_CLAIMED, worker_id, _now(), _now(), job_id),
        )
        return Job(
            id=job_id,
            job_type=row[1],
            payload=json.loads(row[2] or "{}"),
            idempotency_key=row[3],
            attempts=int(row[4]) + 1,
            max_attempts=int(row[5]),
        )


def finish(job_id: int, result: str = "", *, db_path: Path | None = None) -> None:
    conn = _connect(db_path)
    try:
        conn.execute(
            f"UPDATE {TABLE} SET status=?, result=?, finished_at=?, updated_at=? WHERE id=?",
            (STATUS_DONE, result, _now(), _now(), job_id),
        )
        _sync_queue_metric(db_path)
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
        # C5：可重试时写指数退避时间戳，未到点 claim_next 不会认领。
        next_at = _backoff_at(attempts) if will_retry else None
        conn.execute(
            f"UPDATE {TABLE} SET status=?, error=?, next_attempt_at=?, updated_at=? WHERE id=?",
            (new_status, error[:2000], next_at, _now(), job_id),
        )
        _sync_queue_metric(db_path)
        return will_retry
    finally:
        conn.close()


def recover_stale(*, older_than: timedelta = _STALE_AFTER, db_path: Path | None = None) -> int:
    """把认领后超时未完成的 claimed 行放回 pending（worker 崩溃恢复）。

    返回恢复的行数。超过 max_attempts 的直接置 failed（防无限重试）。
    C7：支持按 job_type 分档阈值（``JOB_STALE_TIERS``，分钟），未列出的沿用 ``older_than``。
    （H01 试点：UoW 第二个使用者。）
    """
    p = db_path or JOBS_DB_PATH
    tiers = _stale_tiers()
    now = datetime.now(timezone.utc)
    total = 0
    with SqliteUoW(p) as uow:
        if tiers:
            tiered_types = list(tiers.keys())
            marks = ",".join("?" for _ in tiered_types)
            for job_type, td in tiers.items():
                cutoff = (now - td).isoformat(timespec="seconds")
                cur = uow.execute(
                    f"UPDATE {TABLE} SET status=CASE WHEN attempts >= max_attempts "
                    f"THEN '{STATUS_FAILED}' ELSE '{STATUS_PENDING}' END, "
                    f"error=COALESCE(error,'') || ' [stale-recovered]', updated_at=? "
                    f"WHERE status=? AND job_type=? AND claimed_at < ?",
                    (_now(), STATUS_CLAIMED, job_type, cutoff),
                )
                total += int(cur.rowcount)
            # 未分档的 job_type 用默认 older_than
            default_cutoff = (now - older_than).isoformat(timespec="seconds")
            cur = uow.execute(
                f"UPDATE {TABLE} SET status=CASE WHEN attempts >= max_attempts "
                f"THEN '{STATUS_FAILED}' ELSE '{STATUS_PENDING}' END, "
                f"error=COALESCE(error,'') || ' [stale-recovered]', updated_at=? "
                f"WHERE status=? AND job_type NOT IN ({marks}) AND claimed_at < ?",
                (_now(), STATUS_CLAIMED, *tiered_types, default_cutoff),
            )
            total += int(cur.rowcount)
        else:
            cutoff = (now - older_than).isoformat(timespec="seconds")
            cur = uow.execute(
                f"UPDATE {TABLE} SET status=CASE WHEN attempts >= max_attempts "
                f"THEN '{STATUS_FAILED}' ELSE '{STATUS_PENDING}' END, "
                f"error=COALESCE(error,'') || ' [stale-recovered]', updated_at=? "
                f"WHERE status=? AND claimed_at < ?",
                (_now(), STATUS_CLAIMED, cutoff),
            )
            total += int(cur.rowcount)
    return total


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


@dataclass
class FailedJob:
    """失败作业的只读快照（C8：人工重放用）。"""

    id: int
    job_type: str
    idempotency_key: str
    attempts: int
    max_attempts: int
    error: str
    created_at: str
    updated_at: str
    replay_count: int


def list_failed(*, limit: int = 100, offset: int = 0, db_path: Path | None = None) -> list[FailedJob]:
    """C8：只读列出 ``failed`` 状态作业（按最近失败时间倒序），供运维查看与重放决策。

    纯 SELECT，不影响队列、不触发任何副作用。
    """
    if limit < 0 or offset < 0:
        raise ValueError("limit/offset 不能为负")
    conn = _connect(db_path)
    try:
        if not _table_exists(conn):
            return []
        rows = conn.execute(
            f"SELECT id, job_type, idempotency_key, attempts, max_attempts, error, "
            f"created_at, updated_at, COALESCE(replay_count, 0) "
            f"FROM {TABLE} WHERE status=? ORDER BY updated_at DESC LIMIT ? OFFSET ?",
            (STATUS_FAILED, limit, offset),
        ).fetchall()
        return [
            FailedJob(
                id=int(r[0]),
                job_type=r[1],
                idempotency_key=r[2],
                attempts=int(r[3]),
                max_attempts=int(r[4]),
                error=r[5] or "",
                created_at=r[6] or "",
                updated_at=r[7] or "",
                replay_count=int(r[8]),
            )
            for r in rows
        ]
    finally:
        conn.close()


def replay_job(job_id: int, *, operator: str = "cli", db_path: Path | None = None) -> bool:
    """C8：把一条 ``failed`` 作业重置回 ``pending`` 以便重放。

    仅作用于 ``failed`` 状态（``pending``/``claimed``/``done`` 不被触碰）。
    清零 attempts、error、result、claimed 字段与 next_attempt_at，并记录操作留痕
    （replay_count+1、last_replayed_by/at）。返回是否真的发生了重放。
    """
    if job_id is None or int(job_id) < 0:
        raise ValueError("job_id 非法")
    operator = (operator or "cli").strip() or "cli"
    now = _now()
    conn = _connect(db_path)
    try:
        row = conn.execute(f"SELECT 1 FROM {TABLE} WHERE id=? AND status=?", (int(job_id), STATUS_FAILED)).fetchone()
        if row is None:
            return False  # 不存在或非 failed → 不触碰
        conn.execute(
            f"UPDATE {TABLE} SET status=?, attempts=0, error=NULL, result=NULL, "
            f"claimed_by=NULL, claimed_at=NULL, finished_at=NULL, next_attempt_at=NULL, "
            f"replay_count=COALESCE(replay_count,0)+1, last_replayed_by=?, last_replayed_at=?, "
            f"updated_at=? WHERE id=?",
            (STATUS_PENDING, operator, now, now, int(job_id)),
        )
        _sync_queue_metric(db_path)
        return True
    finally:
        conn.close()


def replay_failed(*, operator: str = "cli", limit: int | None = None, db_path: Path | None = None) -> int:
    """C8：批量重放所有 ``failed`` 作业（可选限量）。返回实际重放条数。"""
    if limit is not None and limit < 0:
        raise ValueError("limit 不能为负")
    operator = (operator or "cli").strip() or "cli"
    now = _now()
    conn = _connect(db_path)
    try:
        if not _table_exists(conn):
            return 0
        sub = f" ORDER BY updated_at ASC LIMIT {int(limit)}" if limit else ""
        cur = conn.execute(
            f"UPDATE {TABLE} SET status=?, attempts=0, error=NULL, result=NULL, "
            f"claimed_by=NULL, claimed_at=NULL, finished_at=NULL, next_attempt_at=NULL, "
            f"replay_count=COALESCE(replay_count,0)+1, last_replayed_by=?, last_replayed_at=?, "
            f"updated_at=? WHERE id IN ("
            f"SELECT id FROM {TABLE} WHERE status=?{sub})",
            (STATUS_PENDING, operator, now, now, STATUS_FAILED),
        )
        count = int(cur.rowcount)
        if count:
            _sync_queue_metric(db_path)
        return count
    finally:
        conn.close()
