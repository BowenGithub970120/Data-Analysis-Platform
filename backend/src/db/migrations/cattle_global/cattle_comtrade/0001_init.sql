-- cattle_global/cattle_comtrade 初始 schema（0001）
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

CREATE TABLE comtrade_trade_by_partner (
            reporter_code INTEGER,
            reporter_name TEXT,
            year INTEGER,
            hs_code TEXT,
            hs_name TEXT,
            flow TEXT,
            partner_code INTEGER,
            partner_iso TEXT,
            partner_desc TEXT,
            partner_name_en TEXT,
            partner_name_cn TEXT,
            qty_kg REAL,
            value_usd REAL,
            row_hash TEXT,
            PRIMARY KEY (reporter_code, year, hs_code, flow, partner_code)
        );

CREATE TABLE comtrade_trade (
        reporter_code INTEGER,
        reporter_name TEXT,
        year INTEGER,
        hs_code TEXT,
        hs_name TEXT,
        flow TEXT,
        qty_kg REAL,
        value_usd REAL,
        row_hash TEXT,
        PRIMARY KEY (reporter_code, year, hs_code, flow)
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
