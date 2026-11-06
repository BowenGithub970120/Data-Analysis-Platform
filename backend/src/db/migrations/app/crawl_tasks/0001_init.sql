-- crawl_tasks.db —— 爬虫任务表（crawler app / SQLiteCrawlTaskRepository）
-- ADR-036：建表权收归 migrations/；backend_gate 禁止在业务代码内联 DDL。
-- 由 SQLiteCrawlTaskRepository._ensure_schema() 在首次取连接时执行（幂等）。
-- 库文件按需创建，启动期不建库；首次生成 data/app/crawl_tasks.db 后，
-- 需重跑 scan_db_catalog.py 刷新本机 data/db_catalog.json（该文件不入仓）。
-- 字段与 CrawlTask 实体及 repositories.py 的 INSERT / UPDATE 保持一致。

CREATE TABLE IF NOT EXISTS crawl_tasks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL,
    source      TEXT    NOT NULL DEFAULT '',
    status      TEXT    NOT NULL DEFAULT 'pending',
    config      TEXT    NOT NULL DEFAULT '{}',
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_crawl_tasks_status ON crawl_tasks (status);
CREATE INDEX IF NOT EXISTS idx_crawl_tasks_created_at ON crawl_tasks (created_at);
