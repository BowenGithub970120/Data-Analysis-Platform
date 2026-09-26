-- cattle_global/cattle_australia 初始 schema（0001）
--
-- 来源：实库 sqlite_master 逐字捕获（2026-09-26，G04 第 3 批静态命中）。
-- 已验证：对空库 apply 后与实库逐项一致（见提交说明）。

-- ⚠️ 仅含静态代码建表点命中的表；参数化 f-string 建的动态表按 Q2 裁决冻结，不在迁移内。

CREATE TABLE fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT, last_data_date TEXT DEFAULT '',
            PRIMARY KEY (source, dataset, slice_key)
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

CREATE TABLE "mla_reports_index" (name TEXT, endpoint TEXT, source TEXT, parameters_json TEXT);

CREATE TABLE "mla_saleyards" (saleyard_id TEXT PRIMARY KEY, saleyard_desc TEXT, state_id TEXT, nrmr_desc TEXT);

CREATE TABLE fetch_state_v2 (
            source      TEXT NOT NULL DEFAULT 'australia_mla',
            report_id   INTEGER NOT NULL,
            from_date   TEXT,
            to_date     TEXT,
            completed   INTEGER DEFAULT 0,
            row_count   INTEGER DEFAULT 0,
            last_data_date TEXT,
            updated_at  TEXT,
            PRIMARY KEY (source, report_id, from_date, to_date)
        );

CREATE TABLE "mla_indicators" (indicator_id INTEGER PRIMARY KEY, indicator_desc TEXT, species_id TEXT, indicator_units TEXT);
