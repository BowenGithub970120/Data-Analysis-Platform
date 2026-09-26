-- crawler/wechat_miniapp 初始 schema（0001）
--
-- 来源：实库 sqlite_master 逐字捕获（2026-09-26，G04 全量）。
-- 已验证：对空库 apply 后与实库逐项一致（见提交说明）。

CREATE TABLE mini_programs (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            appid TEXT,
            description TEXT DEFAULT '',
            auth_config TEXT DEFAULT '{}',
            enabled INTEGER DEFAULT 1,
            crawl_interval INTEGER DEFAULT 60,
            max_articles INTEGER DEFAULT 500,
            created_at TEXT DEFAULT (datetime('now', 'localtime')),
            updated_at TEXT DEFAULT (datetime('now', 'localtime'))
        );

CREATE TABLE wechat_miniapp_prices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_miniapp TEXT,
            product_name TEXT,
            product_category TEXT,
            origin TEXT,
            part TEXT,
            price REAL,
            price_unit TEXT,
            price_type TEXT,
            quantity TEXT,
            quantity_unit TEXT,
            published_date TEXT,
            article_url TEXT,
            article_title TEXT,
            raw_data TEXT DEFAULT '{}',
            created_at TEXT DEFAULT (datetime('now', 'localtime')), price_min REAL, price_max REAL, feeding_mode TEXT DEFAULT "", spec TEXT DEFAULT "", warehouse TEXT DEFAULT "", brand TEXT DEFAULT "", remark TEXT DEFAULT "",
            UNIQUE(source_miniapp, product_name, price, published_date)
        );

CREATE TABLE mini_program_crawl_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            miniapp_id TEXT,
            status TEXT DEFAULT 'running',
            log_line TEXT,
            level TEXT DEFAULT 'INFO',
            created_at TEXT DEFAULT (datetime('now', 'localtime'))
        );

CREATE INDEX idx_miniapp_prices_source
        ON wechat_miniapp_prices(source_miniapp, published_date);

CREATE INDEX idx_miniapp_prices_product
        ON wechat_miniapp_prices(product_name, product_category);

CREATE INDEX idx_miniapp_logs_miniapp
        ON mini_program_crawl_logs(miniapp_id, created_at);

CREATE UNIQUE INDEX idx_wechat_miniapp_prices_uniq
        ON wechat_miniapp_prices (
            source_miniapp, product_name, product_category, origin, part,
            price, price_type, published_date
        );
