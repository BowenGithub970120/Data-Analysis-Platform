-- C8：失败作业人工重放 —— 审计字段
-- 仅新增列，不改既有结构；幂等可重复执行（IF NOT EXISTS 风格）。
ALTER TABLE worker_jobs ADD COLUMN replay_count INTEGER NOT NULL DEFAULT 0;
ALTER TABLE worker_jobs ADD COLUMN last_replayed_at TEXT;
ALTER TABLE worker_jobs ADD COLUMN last_replayed_by TEXT;
