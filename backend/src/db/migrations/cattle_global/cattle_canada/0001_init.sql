-- cattle_global/cattle_canada 初始 schema（0001）
--
-- 来源：实库 sqlite_master 逐字捕获（2026-09-26，G04 第 3 批静态命中）。
-- 已验证：对空库 apply 后与实库逐项一致（见提交说明）。

-- ⚠️ 仅含静态代码建表点命中的表；参数化 f-string 建的动态表按 Q2 裁决冻结，不在迁移内。

CREATE TABLE fetch_state (
        source      TEXT,
        dataset     TEXT,
        slice_key   TEXT,
        completed   INTEGER DEFAULT 0,
        row_count   INTEGER DEFAULT 0,
        updated_at  TEXT, last_data_date TEXT DEFAULT '',
        PRIMARY KEY (source, dataset, slice_key)
    );

CREATE TABLE canada_federal_slaughter_weekly (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            end_dt TEXT NOT NULL,
            commodity_en TEXT NOT NULL,
            commodity_fr TEXT,
            category_en TEXT NOT NULL,
            category_fr TEXT,
            head_count INTEGER NOT NULL,
            UNIQUE(end_dt, commodity_en, category_en)
        );

CREATE TABLE canada_federal_slaughter_monthly (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            month TEXT NOT NULL,
            commodity_en TEXT NOT NULL,
            category_en TEXT NOT NULL,
            head_count INTEGER NOT NULL,
            week_count INTEGER DEFAULT 0,
            UNIQUE(month, commodity_en, category_en)
        );

CREATE TABLE crawl_checkpoint (
                source_name TEXT NOT NULL,
                table_name  TEXT NOT NULL,
                last_key    TEXT,
                last_fetched TEXT NOT NULL,
                total_rows  INTEGER NOT NULL DEFAULT 0,
                extra_state TEXT,
                incremental_column TEXT DEFAULT 'date',
                PRIMARY KEY (source_name, table_name)
            );

CREATE TABLE _fetch_state (
    source_name TEXT PRIMARY KEY,
    last_fetch_at TEXT NOT NULL DEFAULT (datetime('now')),
    last_date TEXT,
    etag TEXT,
    last_modified TEXT,
    row_count INTEGER DEFAULT 0,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX idx_slaughter_weekly_end_dt
        ON canada_federal_slaughter_weekly(end_dt);

CREATE INDEX idx_slaughter_weekly_commodity
        ON canada_federal_slaughter_weekly(commodity_en);

CREATE INDEX idx_slaughter_monthly_month
        ON canada_federal_slaughter_monthly(month);

CREATE INDEX idx_slaughter_monthly_commodity
        ON canada_federal_slaughter_monthly(commodity_en);
