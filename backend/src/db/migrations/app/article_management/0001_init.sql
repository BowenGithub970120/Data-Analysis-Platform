-- app/article_management 初始 schema（0001）
--
-- 来源：实库 sqlite_master 逐字捕获（2026-09-26，G04 全量）。
-- 已验证：对空库 apply 后与实库逐项一致（见提交说明）。

CREATE TABLE articles (
        id TEXT PRIMARY KEY,
        title TEXT NOT NULL,
        content TEXT NOT NULL,
        summary TEXT,
        cover TEXT,
        category TEXT,
        tags TEXT,
        status TEXT NOT NULL DEFAULT 'draft',
        author TEXT,
        source TEXT,
        view_count INTEGER DEFAULT 0,
        like_count INTEGER DEFAULT 0,
        publish_time TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );

CREATE TABLE categories (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        code TEXT NOT NULL UNIQUE,
        sort INTEGER DEFAULT 0,
        article_count INTEGER DEFAULT 0
    , created_at TEXT);

CREATE TABLE tags (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL UNIQUE,
        color TEXT DEFAULT '#409EFF',
        article_count INTEGER DEFAULT 0,
        created_at TEXT NOT NULL
    );

CREATE TABLE trash (
        id TEXT PRIMARY KEY,
        type TEXT NOT NULL,
        data TEXT NOT NULL,
        deleted_at TEXT NOT NULL
    );

CREATE TABLE comments (
        id TEXT PRIMARY KEY,
        article_id TEXT NOT NULL,
        content TEXT NOT NULL,
        author TEXT NOT NULL,
        author_name TEXT NOT NULL,
        is_anonymous INTEGER DEFAULT 0,
        created_at TEXT NOT NULL,
        FOREIGN KEY (article_id) REFERENCES articles(id) ON DELETE CASCADE
    );

CREATE INDEX idx_articles_status ON articles(status);

CREATE INDEX idx_articles_author ON articles(author);

CREATE INDEX idx_articles_created_at ON articles(created_at);

CREATE INDEX idx_comments_article_id ON comments(article_id);

CREATE INDEX idx_comments_created_at ON comments(created_at);
