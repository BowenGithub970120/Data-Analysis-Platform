-- cattle_global/cattle_brazil 初始 schema（0001）
--
-- 来源：实库 sqlite_master 逐字捕获（2026-09-26，G04 第 3 批静态命中）。
-- 已验证：对空库 apply 后与实库逐项一致（见提交说明）。

-- ⚠️ 仅含静态代码建表点命中的表；参数化 f-string 建的动态表按 Q2 裁决冻结，不在迁移内。

CREATE TABLE cepea_precos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        indicador TEXT NOT NULL,
        data TEXT NOT NULL,
        brl_arroba REAL,
        usd_arroba REAL,
        brl_cabeca REAL,
        peso_kg REAL,
        scraped_at TEXT NOT NULL,
        UNIQUE(indicador, data)
    );

CREATE TABLE fetch_state (
        source      TEXT,
        dataset     TEXT,
        slice_key   TEXT,
        completed   INTEGER DEFAULT 0,
        row_count   INTEGER DEFAULT 0,
        updated_at  TEXT, last_data_date TEXT DEFAULT '',
        PRIMARY KEY (source, dataset, slice_key)
    );

CREATE TABLE secex_trade (
                ncm TEXT, hs6 TEXT, state_es TEXT, transport_es TEXT,
                customs_office_es TEXT, country_es TEXT, flow_es TEXT,
                flow_zh TEXT, year INTEGER, month INTEGER, period TEXT,
                value_usd REAL, weight_kg REAL, qty_stat REAL,
                freight_usd REAL, insurance_usd REAL, row_hash TEXT
            );

CREATE TABLE b3_beef_stocks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        date TEXT NOT NULL,
        symbol TEXT NOT NULL,
        symbol_name TEXT,
        open REAL,
        high REAL,
        low REAL,
        close REAL,
        volume REAL,
        market_cap REAL,
        UNIQUE(date, symbol)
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

CREATE TABLE ibge_cattle_hides (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            crawled_at TEXT,
            row_hash TEXT UNIQUE,
            territory TEXT,
            period TEXT,
            period_norm TEXT,
            variable TEXT,
            value REAL,
            unit TEXT
        );

CREATE UNIQUE INDEX idx_cepea_precos_unique ON cepea_precos(indicador, data);
