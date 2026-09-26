-- app/market_prices 初始 schema（0001）
--
-- 来源：实库 sqlite_master 逐字捕获（2026-09-26，G04 全量）。
-- 已验证：对空库 apply 后与实库逐项一致（见提交说明）。

CREATE TABLE products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sku_code TEXT NOT NULL UNIQUE,
            data_source TEXT NOT NULL,
            product_category TEXT,
            origin TEXT NOT NULL,
            feeding_mode TEXT,
            product_name TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

CREATE TABLE prices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sku_code TEXT NOT NULL,
            factory_code TEXT,
            date TEXT NOT NULL,
            supply_type TEXT,
            price_type TEXT,
            price REAL,
            change_value REAL,
            change_ratio REAL,
            compare_date TEXT,
            currency_type TEXT DEFAULT 'CNY',
            grade TEXT,
            created_at TEXT NOT NULL
        , spec VARCHAR(100), warehouse VARCHAR(100), quantity VARCHAR(50));

CREATE TABLE mooket_macro_data (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            factor_name TEXT NOT NULL,
            category_path TEXT NOT NULL,
            product_category TEXT,
            date TEXT NOT NULL,
            metric_value REAL,
            unit TEXT,
            price_type TEXT,
            change_value REAL,
            change_ratio REAL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        , source TEXT, factor_id TEXT, origin TEXT, feeding_mode TEXT, product_name TEXT, compare_date TEXT, raw_json TEXT, sku_code TEXT, factory_code TEXT, spot_price REAL, supply_type TEXT);

CREATE INDEX idx_products_data_source ON products(data_source);

CREATE INDEX idx_products_category ON products(product_category);

CREATE INDEX idx_products_origin ON products(origin);

CREATE INDEX idx_prices_sku_code ON prices(sku_code);

CREATE INDEX idx_prices_date ON prices(date);

CREATE INDEX idx_prices_supply_type ON prices(supply_type);

CREATE INDEX idx_macro_factor ON mooket_macro_data(factor_name);

CREATE INDEX idx_macro_date ON mooket_macro_data(date);

CREATE INDEX idx_mooket_products_product_category ON products(product_category);

CREATE INDEX idx_mooket_products_origin ON products(origin);

CREATE INDEX idx_mooket_products_feeding_mode ON products(feeding_mode);

CREATE INDEX idx_mooket_products_updated_at ON products(updated_at);

CREATE INDEX idx_mooket_products_data_source ON products(data_source);

CREATE INDEX idx_mooket_prices_sku_code ON prices(sku_code);

CREATE INDEX idx_mooket_prices_date ON prices(date);

CREATE INDEX idx_mooket_prices_supply_type ON prices(supply_type);

CREATE INDEX idx_mooket_macro_factor_id ON mooket_macro_data(factor_id);

CREATE INDEX idx_mooket_macro_date ON mooket_macro_data(date);

CREATE INDEX idx_mooket_macro_name ON mooket_macro_data(factor_name);

CREATE INDEX idx_mooket_macro_updated_at ON mooket_macro_data(updated_at);

CREATE UNIQUE INDEX idx_mooket_macro_factor_date ON mooket_macro_data(factor_id, date);

CREATE INDEX idx_products_sku ON products(sku_code);

CREATE INDEX idx_prices_factory_code ON prices(factory_code);

CREATE UNIQUE INDEX uq_prices_btc_dedup
                ON prices(sku_code, factory_code, date, supply_type, price, grade, currency_type)
                WHERE substr(sku_code, 1, 4) = 'BTC_';

CREATE INDEX idx_prices_sku_date_id ON prices(sku_code, date DESC, id DESC);
