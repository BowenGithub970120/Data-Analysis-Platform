-- worker_jobs 增加 next_attempt_at（C5：失败重试指数退避）
--
-- 背景：原 fail() 把可重试任务**立即**放回 pending，某数据源抖动时会连打
-- max_attempts 次（默认 3 次）。加 next_attempt_at 列后，重试前先等一段
-- 指数退避时间；claim_next 过滤该列，未到点不认领。
--
-- NULL = 立即可认领（新投递 / 已恢复 / stale 回收的任务）；
-- 有值 = 该时间戳之前不被认领。

-- SQLite ADD COLUMN 不锁表，对现存行填 NULL（即立即可认领），可在线执行。
ALTER TABLE worker_jobs ADD COLUMN next_attempt_at TEXT;

-- 退避队列的常用过滤：next_attempt_at <= now 且仍未认领的任务。
-- 老任务 next_attempt_at 为 NULL，用 (col IS NULL OR col <= ?) 命中。
CREATE INDEX IF NOT EXISTS idx_worker_jobs_next_attempt
    ON worker_jobs(next_attempt_at, status, priority, created_at);
