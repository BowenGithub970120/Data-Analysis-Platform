-- cattle_global/cattle_europe 补充迁移（0003）：agridata_taxud_import 表
--
-- 来源：src/apps/crawler/cattle_global/infrastructure/adapters/agridata_adapter.py:788
-- 该表原仅靠 adapter 内 CREATE TABLE IF NOT EXISTS 运行时建表。C3 收口（ADR-036）：
-- 迁移须为 schema 真相源。
--
-- 仅经 scripts/migrate.py --apply --db <data/.../cattle_europe.db> 手动应用，
-- 绝不自动执行（runner.check_not_auto_wired 锁死）。IF NOT EXISTS 保证幂等。

CREATE TABLE IF NOT EXISTS agridata_taxud_import (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_state_code TEXT NOT NULL,
    member_state_name TEXT,
    product_name TEXT NOT NULL,
    partner_country TEXT,
    begin_date TEXT NOT NULL,
    end_date TEXT,
    price REAL NOT NULL,
    price_currency TEXT DEFAULT 'EUR',
    created_at TEXT DEFAULT (datetime('now')),
    UNIQUE(member_state_code, begin_date, product_name, partner_country)
);
