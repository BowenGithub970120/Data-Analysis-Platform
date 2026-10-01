-- cattle_global/cattle_usa 补充迁移（0003）：wasde_data_v2 表
--
-- 来源：src/apps/crawler/cattle_global/infrastructure/collectors/wasde_collector.py:196
-- 注：wasde_data_v2 由 collector 内 ALTER/RENAME 迁移逻辑从 wasde_data 生成；
--     此处仅固化最终表结构为迁移真相源（C3 收口 / ADR-036）。
--
-- 仅经 scripts/migrate.py --apply --db <data/.../cattle_usa.db> 手动应用，
-- 绝不自动执行（runner.check_not_auto_wired 锁死）。IF NOT EXISTS 保证幂等。

CREATE TABLE IF NOT EXISTS wasde_data_v2 (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    commodity TEXT NOT NULL,
    region TEXT NOT NULL DEFAULT 'World',
    metric TEXT NOT NULL,
    value REAL,
    unit TEXT,
    UNIQUE(date, commodity, region, metric)
);
