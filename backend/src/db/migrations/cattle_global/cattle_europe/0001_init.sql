-- cattle_global/cattle_europe 初始 schema（0001）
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

CREATE TABLE agridata_beef_prices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            member_state_code TEXT NOT NULL,
            member_state_name TEXT,
            product_category TEXT NOT NULL DEFAULT '',
            product_name TEXT NOT NULL DEFAULT '',
            begin_date TEXT NOT NULL,
            end_date TEXT,
            price REAL NOT NULL,
            price_currency TEXT DEFAULT 'EUR',
            price_unit TEXT DEFAULT '€/100Kg',
            week_number INTEGER,
            created_at TEXT DEFAULT (datetime('now')),
            UNIQUE(member_state_code, begin_date, product_category, product_name)
        );

CREATE TABLE agridata_cereal_prices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            member_state_code TEXT NOT NULL,
            member_state_name TEXT,
            product_name TEXT NOT NULL DEFAULT '',
            begin_date TEXT NOT NULL,
            end_date TEXT,
            price REAL NOT NULL,
            price_currency TEXT DEFAULT 'EUR',
            price_unit TEXT DEFAULT '€/tonne',
            market_name TEXT,
            stage_name TEXT,
            week_number INTEGER,
            created_at TEXT DEFAULT (datetime('now')),
            UNIQUE(member_state_code, begin_date, product_name, market_name, stage_name)
        );

CREATE TABLE agridata_dairy_prices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            member_state_code TEXT NOT NULL,
            member_state_name TEXT,
            product_name TEXT NOT NULL,
            begin_date TEXT NOT NULL,
            end_date TEXT,
            price REAL NOT NULL,
            price_currency TEXT DEFAULT 'EUR',
            price_unit TEXT DEFAULT '€/100Kg',
            created_at TEXT DEFAULT (datetime('now')),
            UNIQUE(member_state_code, begin_date, product_name)
        );

CREATE TABLE agridata_raw_milk_prices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            member_state_code TEXT NOT NULL,
            member_state_name TEXT,
            product_name TEXT NOT NULL,
            begin_date TEXT NOT NULL,
            end_date TEXT,
            price REAL NOT NULL,
            price_currency TEXT DEFAULT 'EUR',
            price_unit TEXT DEFAULT '€/100Kg',
            created_at TEXT DEFAULT (datetime('now')),
            UNIQUE(member_state_code, begin_date, product_name)
        );

CREATE TABLE "euro_milk_price" ("milkitem_es" TEXT, "dairyprod_es" TEXT, "unit" TEXT, "geo_es" TEXT, "year" INTEGER, "month" INTEGER, "period" TEXT, "value" REAL, "row_hash" TEXT UNIQUE);

CREATE TABLE comext_beef_trade ("product" TEXT, "flow" TEXT, "time" TEXT, "value" TEXT, "unit" TEXT, "reporter" TEXT, "partner" REAL);

CREATE TABLE _fetch_state (
    source_name TEXT PRIMARY KEY,
    last_fetch_at TEXT NOT NULL DEFAULT (datetime('now')),
    last_date TEXT,
    etag TEXT,
    last_modified TEXT,
    row_count INTEGER DEFAULT 0,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE agridata_pigmeat_prices (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    member_state_code TEXT NOT NULL,
                    member_state_name TEXT,
                    product_category TEXT NOT NULL,
                    product_name TEXT NOT NULL,
                    begin_date TEXT NOT NULL,
                    end_date TEXT,
                    price REAL NOT NULL,
                    price_currency TEXT DEFAULT 'EUR',
                    price_unit TEXT DEFAULT '€/100Kg',
                    created_at TEXT DEFAULT (datetime('now')),
                    UNIQUE(member_state_code, begin_date, product_category, product_name)
                );

CREATE TABLE agridata_sheep_prices (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    member_state_code TEXT NOT NULL,
                    member_state_name TEXT,
                    product_category TEXT NOT NULL,
                    product_name TEXT NOT NULL,
                    begin_date TEXT NOT NULL,
                    end_date TEXT,
                    price REAL NOT NULL,
                    price_currency TEXT DEFAULT 'EUR',
                    price_unit TEXT DEFAULT '€/100Kg',
                    created_at TEXT DEFAULT (datetime('now')),
                    UNIQUE(member_state_code, begin_date, product_category, product_name)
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

CREATE TABLE euro_beef_trade ("product" TEXT, "flow" TEXT, "time" TEXT, "value" TEXT, "unit" TEXT, "reporter" TEXT, "partner" REAL);

CREATE INDEX idx_beef_date ON agridata_beef_prices(begin_date);

CREATE INDEX idx_beef_country ON agridata_beef_prices(member_state_code);

CREATE INDEX idx_cereal_date ON agridata_cereal_prices(begin_date);

CREATE INDEX idx_cereal_country ON agridata_cereal_prices(member_state_code);

CREATE INDEX idx_agridata_beef_date
                    ON agridata_beef_prices(member_state_code, begin_date);

CREATE INDEX idx_agridata_beef_category
                    ON agridata_beef_prices(product_category, product_name);

CREATE INDEX idx_agridata_cereal_date
                    ON agridata_cereal_prices(member_state_code, begin_date);
