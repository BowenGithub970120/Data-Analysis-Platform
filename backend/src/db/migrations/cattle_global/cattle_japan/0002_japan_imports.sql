-- cattle_global/cattle_japan 补充迁移（0002）：japan_imports 表
--
-- 来源：src/apps/crawler/cattle_global/infrastructure/adapters/japan_maff.py:36
-- 该表原仅靠 adapter 内 CREATE TABLE IF NOT EXISTS 运行时建表。C3 收口（ADR-036）：
-- 迁移须为 schema 真相源。
--
-- 仅经 scripts/migrate.py --apply --db <data/.../cattle_japan.db> 手动应用，
-- 绝不自动执行（runner.check_not_auto_wired 锁死）。IF NOT EXISTS 保证幂等。

CREATE TABLE IF NOT EXISTS japan_imports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    origin TEXT NOT NULL,
    product TEXT NOT NULL DEFAULT 'Beef',
    value_jpy REAL,
    quantity_kg REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, origin, product)
);
