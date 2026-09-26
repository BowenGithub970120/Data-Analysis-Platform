-- app/beef 初始 schema（0001）
--
-- 来源：实库 sqlite_master 逐字捕获（2026-09-26，G04 全量）。
-- 已验证：对空库 apply 后与实库逐项一致（见提交说明）。

CREATE TABLE articles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT,
                url TEXT,
                source TEXT,
                category TEXT,
                summary TEXT,
                publish_time TEXT,
                crawl_time TEXT,
                product_type TEXT,
                created_at TEXT,
                is_junk INTEGER DEFAULT 0,
                content TEXT DEFAULT '',
                crawled_at TEXT DEFAULT (datetime('now')),
                metadata TEXT DEFAULT '{}'
            );
