-- crawler/wechat_oa 初始 schema（0001）
--
-- 来源：实库 sqlite_master 逐字捕获（2026-09-26，G04 全量）。
-- 已验证：对空库 apply 后与实库逐项一致（见提交说明）。

CREATE TABLE wechat_oa_prices (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            source_miniapp  TEXT DEFAULT '',
            product_name    TEXT DEFAULT '',
            product_category TEXT DEFAULT '',
            origin          TEXT DEFAULT '',
            part            TEXT DEFAULT '',
            price           REAL,
            price_min       REAL,
            price_max       REAL,
            price_unit      TEXT DEFAULT '',
            price_type      TEXT DEFAULT '',
            quantity        TEXT DEFAULT '',
            quantity_unit   TEXT DEFAULT '',
            published_date  TEXT DEFAULT '',
            article_url     TEXT DEFAULT '',
            article_title   TEXT DEFAULT '',
            raw_data        TEXT DEFAULT '',
            feeding_mode    TEXT DEFAULT '',
            spec            TEXT DEFAULT '',
            warehouse       TEXT DEFAULT '',
            brand           TEXT DEFAULT '',
            remark          TEXT DEFAULT '',
            created_at      TEXT DEFAULT (datetime('now','localtime'))
        , currency TEXT DEFAULT 'RMB');

CREATE UNIQUE INDEX idx_wechat_oa_prices_uniq
        ON wechat_oa_prices (
            source_miniapp, product_name, product_category, origin, part,
            price, price_type, published_date
        );

CREATE INDEX idx_wechat_oa_prices_published_date ON wechat_oa_prices(published_date);

CREATE INDEX idx_wechat_oa_prices_created_at ON wechat_oa_prices(created_at);

CREATE INDEX idx_wechat_oa_date ON wechat_oa_prices(published_date);

CREATE INDEX idx_wechat_oa_source ON wechat_oa_prices(source_miniapp);
