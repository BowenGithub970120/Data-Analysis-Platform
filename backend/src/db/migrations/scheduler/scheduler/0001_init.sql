-- scheduler/scheduler 初始 schema（0001）
--
-- 来源：实库 sqlite_master 逐字捕获（2026-09-26，G04 全量）。
-- 已验证：对空库 apply 后与实库逐项一致（见提交说明）。

CREATE TABLE scheduled_tasks (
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
                );
