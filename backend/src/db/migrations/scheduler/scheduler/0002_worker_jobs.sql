-- scheduler.db 新增 worker_jobs 表（J02+J02b：job 表 + 幂等键）
--
-- 这是 migrations/ 框架的**第一次真实加表**（此前 36 库全是基线记账）。
-- 宿主库选 data/scheduler/scheduler.db：job 队列与调度器同域，且该库当前只有
-- scheduled_tasks 一张表，职责干净。
--
-- J02b 的 P0 判据就落在这里：idempotency_key 有 UNIQUE 索引 —— 没有它，
-- J03 的中间态（进程内 + worker 并存）= 同一任务执行两次且无法去重。

CREATE TABLE IF NOT EXISTS worker_jobs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    idempotency_key TEXT    NOT NULL,
    job_type        TEXT    NOT NULL,
    payload         TEXT    NOT NULL DEFAULT '{}',
    status          TEXT    NOT NULL DEFAULT 'pending',
    priority        INTEGER NOT NULL DEFAULT 5,
    attempts        INTEGER NOT NULL DEFAULT 0,
    max_attempts    INTEGER NOT NULL DEFAULT 3,
    claimed_by      TEXT,
    claimed_at      TEXT,
    finished_at     TEXT,
    result          TEXT,
    error           TEXT,
    created_at      TEXT    NOT NULL,
    updated_at      TEXT    NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_worker_jobs_idempotency
    ON worker_jobs(idempotency_key);

CREATE INDEX IF NOT EXISTS idx_worker_jobs_status
    ON worker_jobs(status, priority, created_at);
