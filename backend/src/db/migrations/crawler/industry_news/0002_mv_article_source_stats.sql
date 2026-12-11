-- C4：物化读模型 —— 文章来源统计（读卸载 / 防接口漂移）
--
-- 写路径照常写 articles 表；本表由 scheduler 定时刷新
-- （industry_news_crawler.infrastructure.persistence.db_modules.article_stats_mv
--   .refresh_article_source_stats）。
-- 读路径只查本表（get_article_source_stats），与写者解耦，可用 query_only 读连接。
--
-- 仅新增表，不改既有结构；幂等可重复执行（IF NOT EXISTS）。

CREATE TABLE IF NOT EXISTS mv_article_source_stats (
    source       TEXT    NOT NULL,
    cnt          INTEGER NOT NULL DEFAULT 0,
    refreshed_at TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    PRIMARY KEY (source)
);
