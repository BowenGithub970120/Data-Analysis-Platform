-- app/shipping_freight 初始 schema（0001）
--
-- 来源：实库 sqlite_master 逐字捕获（2026-09-26，G04 全量）。
-- 已验证：对空库 apply 后与实库逐项一致（见提交说明）。

CREATE TABLE shipping_routes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    route_code TEXT NOT NULL UNIQUE,
    route_name TEXT NOT NULL,
    source TEXT NOT NULL,
    origin_region TEXT NOT NULL,
    origin_countries TEXT NOT NULL DEFAULT '[]',
    destination TEXT NOT NULL,
    unit TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE shipping_prices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    route_id INTEGER NOT NULL REFERENCES shipping_routes(id) ON DELETE CASCADE,
    price_date TEXT NOT NULL,
    index_value REAL NOT NULL,
    prev_value REAL,
    change_pct REAL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(route_id, price_date)
);

CREATE TABLE shipping_crawl_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    status TEXT NOT NULL,
    records_count INTEGER NOT NULL DEFAULT 0,
    error_message TEXT,
    crawled_at TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE scfis_futures (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trade_date DATE NOT NULL,
    open REAL NOT NULL,
    high REAL NOT NULL,
    low REAL NOT NULL,
    close REAL NOT NULL,
    settle REAL,
    volume INTEGER NOT NULL DEFAULT 0,
    open_interest INTEGER NOT NULL DEFAULT 0,
    contract_type VARCHAR(20) NOT NULL,
    created_at DATETIME DEFAULT (datetime('now')),
    UNIQUE(trade_date, contract_type)
  );

CREATE INDEX idx_routes_source ON shipping_routes(source);

CREATE INDEX idx_routes_code ON shipping_routes(route_code);

CREATE INDEX idx_prices_route ON shipping_prices(route_id);

CREATE INDEX idx_prices_date ON shipping_prices(price_date);

CREATE INDEX idx_logs_source ON shipping_crawl_logs(source);
