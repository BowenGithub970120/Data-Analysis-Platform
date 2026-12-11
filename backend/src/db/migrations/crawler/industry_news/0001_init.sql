-- crawler/beef_cattle_articles 初始 schema（0001）
--
-- 来源：实库 sqlite_master 逐字捕获（2026-09-26，G04 全量）。
-- 已验证：对空库 apply 后与实库逐项一致（见提交说明）。

CREATE TABLE articles (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            title        TEXT NOT NULL,
            url          TEXT UNIQUE NOT NULL,
            url_hash     TEXT UNIQUE NOT NULL,
            source       TEXT,
            category     TEXT,
            summary      TEXT,
            publish_time TEXT,
            crawl_time   TEXT,
            created_at   TEXT DEFAULT (datetime('now','localtime'))
        , product_type TEXT DEFAULT '', content TEXT DEFAULT '', content_fetched_at TEXT DEFAULT '', images_dir TEXT DEFAULT '', pdf_urls TEXT DEFAULT NULL, pdf_count INTEGER DEFAULT NULL, file_urls TEXT DEFAULT NULL, file_info TEXT DEFAULT NULL, is_junk INTEGER DEFAULT 0);

CREATE TABLE scheduler_config (
            id       INTEGER PRIMARY KEY CHECK (id = 1),
            enabled  INTEGER DEFAULT 1,
            interval_hours INTEGER DEFAULT 6,
            updated_at TEXT DEFAULT (datetime('now','localtime'))
        , global_limit TEXT DEFAULT '10', per_spider_limits TEXT DEFAULT '{}', show_limit_settings INTEGER DEFAULT '0', show_spider_schedules INTEGER DEFAULT '0', proxy_enabled INTEGER DEFAULT 0, proxy_url TEXT DEFAULT '');

CREATE TABLE crawl_logs (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            started_at TEXT,
            ended_at   TEXT,
            status     TEXT,
            total_new  INTEGER DEFAULT 0,
            detail     TEXT
        );

CREATE TABLE wechat_config (
            id         INTEGER PRIMARY KEY CHECK (id = 1),
            cookie     TEXT DEFAULT '',
            token      TEXT DEFAULT '',
            updated_at TEXT DEFAULT (datetime('now','localtime')),
            note       TEXT DEFAULT ''
        );

CREATE TABLE wechat_accounts (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            name       TEXT NOT NULL,
            gh_id      TEXT NOT NULL UNIQUE,
            enabled    INTEGER DEFAULT 1,
            created_at TEXT DEFAULT (datetime('now','localtime'))
        );

CREATE TABLE articles_archive (
            id           INTEGER PRIMARY KEY,
            title        TEXT NOT NULL,
            url          TEXT UNIQUE NOT NULL,
            url_hash     TEXT UNIQUE NOT NULL,
            source       TEXT,
            category     TEXT,
            summary      TEXT,
            publish_time TEXT,
            crawl_time   TEXT,
            product_type TEXT DEFAULT '',
            created_at   TEXT,
            archived_at  TEXT DEFAULT (datetime('now','localtime'))
        );

CREATE TABLE spider_schedule (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            spider_name     TEXT UNIQUE NOT NULL,
            spider_title    TEXT NOT NULL,
            enabled         INTEGER DEFAULT 1,
            interval_hours  INTEGER DEFAULT 6,
            last_run_time   TEXT,
            next_run_time   TEXT,
            created_at      TEXT DEFAULT (datetime('now','localtime')),
            updated_at      TEXT DEFAULT (datetime('now','localtime'))
        );

CREATE TABLE crawl_progress (
            id              INTEGER PRIMARY KEY CHECK (id = 1),
            running         INTEGER DEFAULT 0,
            current_spider  TEXT DEFAULT '',
            total_spiders   INTEGER DEFAULT 0,
            completed_spiders INTEGER DEFAULT 0,
            spider_progress TEXT DEFAULT '{}',
            start_time      TEXT,
            updated_at      TEXT DEFAULT (datetime('now','localtime'))
        );

CREATE TABLE spider_crawl_state (
            spider_name     TEXT PRIMARY KEY,
            last_crawl_time TEXT,           -- 最后爬取时间
            last_article_date TEXT,         -- 最后爬取到的文章发布日期
            total_articles  INTEGER DEFAULT 0,
            new_articles    INTEGER DEFAULT 0,
            updated_at      TEXT DEFAULT (datetime('now','localtime'))
        );

CREATE TABLE monitor_schedule_config (
            id       INTEGER PRIMARY KEY CHECK (id = 1),
            enabled  INTEGER DEFAULT 1,
            interval_hours REAL DEFAULT 24,    -- 支持小数(0.5=30分钟)
            updated_at TEXT DEFAULT (datetime('now','localtime'))
        , cifer_interval_hours REAL DEFAULT 24, meat_interval_hours REAL DEFAULT 24, suspended_interval_hours REAL DEFAULT 24, cifer_enabled INTEGER DEFAULT 1, meat_enabled INTEGER DEFAULT 1, suspended_enabled INTEGER DEFAULT 1, cifer_categories TEXT DEFAULT '["0101"]');

CREATE TABLE monitor_change_records (
            id                  INTEGER PRIMARY KEY AUTOINCREMENT,
            source              TEXT NOT NULL,
            enterprise_name     TEXT NOT NULL,
            register_no         TEXT,
            change_type         TEXT NOT NULL,
            old_status          TEXT,
            new_status          TEXT,
            detected_at         TEXT DEFAULT (datetime('now','localtime'))
        , change_details TEXT DEFAULT '');

CREATE TABLE monitor_progress (
            id              INTEGER PRIMARY KEY CHECK (id = 1),
            cifer_running   INTEGER DEFAULT 0,
            cifer_progress  REAL DEFAULT 0,
            cifer_current_page INTEGER DEFAULT 0,
            cifer_total_pages INTEGER DEFAULT 0,
            meat_running    INTEGER DEFAULT 0,
            meat_progress   REAL DEFAULT 0,
            meat_current_page INTEGER DEFAULT 0,
            meat_total_pages INTEGER DEFAULT 0,
            suspended_running INTEGER DEFAULT 0,
            suspended_progress REAL DEFAULT 0,
            suspended_current_page INTEGER DEFAULT 0,
            suspended_total_pages INTEGER DEFAULT 0,
            updated_at      TEXT DEFAULT (datetime('now','localtime'))
        );

CREATE TABLE keyword_groups (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT UNIQUE NOT NULL,
            description TEXT DEFAULT '',
            keywords    TEXT DEFAULT '[]',   -- JSON 数组
            weight      INTEGER DEFAULT 2,   -- 命中加分（排除词组用负值）
            is_exclude  INTEGER DEFAULT 0,   -- 1=排除词组
            enabled     INTEGER DEFAULT 1,
            created_at  TEXT DEFAULT (datetime('now','localtime')),
            updated_at  TEXT DEFAULT (datetime('now','localtime'))
        );

CREATE TABLE spider_filter_config (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            spider_name  TEXT UNIQUE NOT NULL,
            spider_title TEXT NOT NULL DEFAULT '',
            enabled      INTEGER DEFAULT 1,   -- 0=跳过过滤直接通过
            min_score    INTEGER DEFAULT 1,   -- 通过阈值
            group_ids    TEXT DEFAULT '[]',   -- 引用的 keyword_groups.id 列表（JSON）
            created_at   TEXT DEFAULT (datetime('now','localtime')),
            updated_at   TEXT DEFAULT (datetime('now','localtime'))
        );

CREATE TABLE db_meta (
            key   TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

CREATE TABLE "monitor_enterprises" (
        id                  INTEGER PRIMARY KEY AUTOINCREMENT,
        source              TEXT NOT NULL,
        enterprise_name     TEXT NOT NULL,
        register_no         TEXT,
        country             TEXT,
        region              TEXT,
        product_category    TEXT,
        product_types       TEXT,
        status              TEXT,
        note                TEXT,
        url                 TEXT,
        publish_time        TEXT,
        crawl_time          TEXT,
        UNIQUE(source, enterprise_name, register_no, product_category)
    );

CREATE TABLE monitor_enterprises_new (
	id INTEGER NOT NULL, 
	name VARCHAR NOT NULL, 
	url VARCHAR, 
	status VARCHAR, 
	last_checked VARCHAR, 
	created_at VARCHAR, 
	PRIMARY KEY (id)
);

CREATE VIRTUAL TABLE articles_fts USING fts5(
        title, summary, source,
        tokenize='unicode61'
    );

CREATE INDEX idx_source       ON articles(source);

CREATE INDEX idx_category     ON articles(category);

CREATE INDEX idx_publish_time ON articles(publish_time);

CREATE INDEX idx_crawl_time   ON articles(crawl_time);

CREATE INDEX idx_cat_pub           ON articles(category, publish_time DESC);

CREATE INDEX idx_src_pub           ON articles(source, publish_time DESC);

CREATE INDEX idx_arc_source   ON articles_archive(source);

CREATE INDEX idx_arc_pub      ON articles_archive(publish_time);

CREATE INDEX idx_monitor_changes_time ON monitor_change_records(detected_at DESC);

CREATE INDEX idx_monitor_change_type ON monitor_change_records(change_type);

CREATE INDEX idx_monitor_source ON monitor_enterprises(source);

CREATE INDEX idx_monitor_country ON monitor_enterprises(country);

CREATE INDEX idx_monitor_status ON monitor_enterprises(status);

CREATE INDEX idx_monitor_category ON monitor_enterprises(product_category);

CREATE INDEX idx_articles_publish_time ON articles(publish_time);

CREATE INDEX idx_articles_crawl_time ON articles(crawl_time);
