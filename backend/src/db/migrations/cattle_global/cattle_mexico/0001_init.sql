-- cattle_global/cattle_mexico 初始 schema（0001）
--
-- 来源：实库 sqlite_master 逐字捕获（2026-09-26，G04 第 3 批静态命中）。
-- 已验证：对空库 apply 后与实库逐项一致（见提交说明）。

-- ⚠️ 仅含静态代码建表点命中的表；参数化 f-string 建的动态表按 Q2 裁决冻结，不在迁移内。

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

CREATE TABLE mexico_slaughter (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT '',
    species TEXT NOT NULL DEFAULT 'Cattle',
    category TEXT NOT NULL DEFAULT '',
    head_count INTEGER DEFAULT 0,
    carcass_weight_kg REAL,
    unit TEXT NOT NULL DEFAULT 'HEAD',
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')), source TEXT NOT NULL DEFAULT 'FAOSTAT',
    UNIQUE(date, state, species, category)
);

CREATE TABLE mexico_exports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    destination TEXT NOT NULL,
    product TEXT NOT NULL DEFAULT 'Beef',
    value_usd REAL,
    quantity_kg REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, destination, product)
);

CREATE UNIQUE INDEX uq_mexico_slaughter_full ON mexico_slaughter(date, state, species, category, source);
