-- app/global_psd 初始 schema（0001）
--
-- 来源：实库 sqlite_master 逐字捕获（2026-09-26，G04 全量）。
-- 已验证：对空库 apply 后与实库逐项一致（见提交说明）。

CREATE TABLE psd_countries (
        iso_code    TEXT PRIMARY KEY,
        name_zh     TEXT NOT NULL,
        name_en     TEXT,
        region      TEXT,
        is_eu       INTEGER DEFAULT 0,
        psd_code    TEXT,
        created_at  TEXT NOT NULL
    , data_source TEXT DEFAULT "usda_api");

CREATE TABLE psd_commodities (
        code        TEXT PRIMARY KEY,
        name_zh     TEXT,
        name_en     TEXT,
        unit        TEXT,
        created_at  TEXT NOT NULL
    );

CREATE TABLE psd_raw (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        country_code    TEXT NOT NULL,
        commodity_code  TEXT NOT NULL,
        market_year     INTEGER NOT NULL,
        attribute_id    INTEGER,
        attribute_label TEXT NOT NULL,
        unit_id         INTEGER,
        unit_desc       TEXT,
        value           REAL,
        source          TEXT,
        fetched_at      TEXT NOT NULL, is_forecast INTEGER DEFAULT 0,
        UNIQUE(country_code, commodity_code, market_year, attribute_label)
    );

CREATE TABLE psd_pull_log (
        id                    INTEGER PRIMARY KEY AUTOINCREMENT,
        pull_at               TEXT NOT NULL,
        trigger               TEXT,
        status                TEXT,
        countries_attempted   INTEGER DEFAULT 0,
        countries_succeeded   INTEGER DEFAULT 0,
        records_inserted      INTEGER DEFAULT 0,
        records_updated       INTEGER DEFAULT 0,
        error_message         TEXT,
        duration_seconds      REAL
    );

CREATE TABLE china_beef_cost_benefit (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        indicator_name  TEXT NOT NULL,
        category        TEXT NOT NULL,
        year            INTEGER NOT NULL,
        value           REAL,
        unit            TEXT,
        sort_order      INTEGER DEFAULT 0,
        is_verified     INTEGER DEFAULT 1,
        verify_note     TEXT,
        uploaded_at     TEXT NOT NULL,
        UNIQUE(indicator_name, year)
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

CREATE INDEX idx_psd_raw_country ON psd_raw(country_code);

CREATE INDEX idx_psd_raw_year ON psd_raw(market_year);

CREATE INDEX idx_psd_raw_label ON psd_raw(attribute_label);

CREATE INDEX idx_pull_log_pull_at ON psd_pull_log(pull_at DESC);

CREATE INDEX idx_cost_benefit_category ON china_beef_cost_benefit(category);

CREATE INDEX idx_cost_benefit_year ON china_beef_cost_benefit(year);
