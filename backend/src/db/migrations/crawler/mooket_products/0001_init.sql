-- crawler/mooket_products 初始 schema（0001）
--
-- 来源：实库 sqlite_master 逐字捕获（2026-09-26，G04 全量）。
-- 已验证：对空库 apply 后与实库逐项一致（见提交说明）。

CREATE TABLE products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sku_code TEXT NOT NULL UNIQUE,
                origin TEXT NOT NULL,
                feeding_mode TEXT,
                product_name TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            , product_category TEXT);

CREATE TABLE prices (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sku_code TEXT NOT NULL,
        factory_code TEXT,
        date TEXT,
        price_type TEXT,
        spot_price REAL,
        change_value REAL,
        change_ratio REAL,
        compare_date TEXT,
        created_at TEXT,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP
    );

CREATE TABLE mooket_macro_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                factor_id TEXT NOT NULL,
                factor_name TEXT NOT NULL,
                category_path TEXT,
                product_category TEXT,
                origin TEXT,
                feeding_mode TEXT,
                product_name TEXT,
                date TEXT NOT NULL,
                metric_value REAL,
                unit TEXT,
                price_type TEXT,
                compare_date TEXT,
                change_value REAL,
                change_ratio REAL,
                source TEXT NOT NULL DEFAULT 'macro_api',
                raw_json TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL, sku_code TEXT, factory_code TEXT, spot_price REAL, supply_type TEXT,
                UNIQUE(factor_id, date)
            );

CREATE INDEX idx_mooket_products_origin ON products(origin);

CREATE INDEX idx_mooket_products_feeding_mode ON products(feeding_mode);

CREATE INDEX idx_mooket_products_updated_at ON products(updated_at);

CREATE INDEX idx_mooket_products_product_category ON products(product_category);

CREATE INDEX idx_sku_code ON prices(sku_code);

CREATE INDEX idx_date ON prices(date);

CREATE INDEX idx_mooket_prices_sku_code ON prices(sku_code);

CREATE INDEX idx_mooket_prices_factory_code ON prices(factory_code);

CREATE INDEX idx_mooket_prices_date ON prices(date);

CREATE INDEX idx_mooket_macro_factor_id ON mooket_macro_data(factor_id);

CREATE INDEX idx_mooket_macro_date ON mooket_macro_data(date);

CREATE INDEX idx_mooket_macro_name ON mooket_macro_data(factor_name);

CREATE INDEX idx_mooket_macro_updated_at ON mooket_macro_data(updated_at);

CREATE INDEX idx_mooket_prices_created_at ON prices(created_at);
