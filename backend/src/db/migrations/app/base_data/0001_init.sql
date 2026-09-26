-- base_data.db 初始 schema（0001）
--
-- 来源：**实库权威形状**（data/app/base_data.db 的 sqlite_master 逐字捕获，2026-09-26）。
-- 为什么由实库捕获：该库的 6 张表在仓库里**没有任何代码建表点**（G01 复核：products 的建表点
-- 属于 crawler 各库；base_data_service.py 只读不建表）—— 即该库的 schema 此前只存在于库内，
-- 换一台机器就丢。本文件把它第一次变成代码资产。
-- 已验证：对空库 apply 后的 sqlite_master（表/列/索引）与实库逐项一致（见提交说明）。

-- TABLE: payment_banks
CREATE TABLE payment_banks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            bank_name TEXT NOT NULL UNIQUE,
            rate REAL,
            min_fee REAL,
            max_fee REAL,
            telegram_fee REAL,
            discount_spread REAL,
            handling_fee_formula TEXT,
            is_active INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

-- TABLE: products
CREATE TABLE products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_name TEXT NOT NULL UNIQUE,
            vat_rate REAL,
            product_type TEXT,
            meat_type TEXT,
            is_active INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

-- TABLE: countries
CREATE TABLE countries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            country_name TEXT NOT NULL UNIQUE,
            default_payment_days INTEGER,
            has_trade_agreement INTEGER DEFAULT 0,
            is_active INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

-- TABLE: categories
CREATE TABLE categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category_name TEXT NOT NULL UNIQUE,
            meat_type TEXT,
            is_active INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

-- TABLE: tax_rates
CREATE TABLE tax_rates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            country_name TEXT,
            category_name TEXT,
            tariff_rate REAL,
            vat_rate REAL,
            effective_date DATE,
            notes TEXT,
            is_active INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

-- TABLE: currencies
CREATE TABLE currencies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            currency_code TEXT NOT NULL UNIQUE,
            currency_name TEXT,
            is_active INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
