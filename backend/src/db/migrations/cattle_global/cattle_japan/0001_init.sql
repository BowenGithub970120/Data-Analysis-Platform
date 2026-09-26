-- cattle_global/cattle_japan 初始 schema（0001）
--
-- 来源：实库 sqlite_master 逐字捕获（2026-09-26，G04 第 3 批静态命中）。
-- 已验证：对空库 apply 后与实库逐项一致（见提交说明）。

-- ⚠️ 仅含静态代码建表点命中的表；参数化 f-string 建的动态表按 Q2 裁决冻结，不在迁移内。

CREATE TABLE japan_estat_slaughter (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    area TEXT NOT NULL DEFAULT '全国',
    category TEXT NOT NULL DEFAULT '',
    head_count INTEGER DEFAULT 0,
    carcass_weight_kg REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, area, category)
);

CREATE TABLE japan_estat_production (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    area TEXT NOT NULL DEFAULT '全国',
    category TEXT NOT NULL DEFAULT '',
    production_kg REAL,
    head_count INTEGER DEFAULT 0,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, area, category)
);

CREATE TABLE japan_estat_price (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    area TEXT NOT NULL DEFAULT '全国',
    category TEXT NOT NULL DEFAULT '',
    price_jpy_per_kg REAL,
    price_jpy_per_head REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, area, category)
);

CREATE TABLE japan_estat_inventory (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    area TEXT NOT NULL DEFAULT '全国',
    category TEXT NOT NULL DEFAULT '',
    head_count INTEGER DEFAULT 0,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, area, category)
);

CREATE TABLE japan_estat_trade (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    flow TEXT NOT NULL DEFAULT 'import',
    partner TEXT NOT NULL DEFAULT '',
    product TEXT NOT NULL DEFAULT 'Beef',
    quantity_kg REAL,
    value_usd REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, flow, partner, product)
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
