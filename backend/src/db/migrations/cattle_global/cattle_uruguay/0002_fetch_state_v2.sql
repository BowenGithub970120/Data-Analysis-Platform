-- cattle_global/cattle_uruguay fetch_state_v2 建表（Q3 v1->v2 迁移 · 阶段二）
--
-- 建表权收归 migrations/（ADR-036）：运行期不再 CREATE TABLE fetch_state_v2。
-- 部署期由 backend/scripts/migrate.py --apply 执行（默认 dry-run）。
-- cattle_uruguay.db 内所有源（uruguay）共用本表，
-- 按 (source, report_id, from_date, to_date) 区分窗口；
-- report_id 形如 "<dataset>#<sheet>"（uruguay 多子表场景）。

CREATE TABLE fetch_state_v2 (
    source        TEXT NOT NULL,
    report_id     TEXT NOT NULL,
    from_date     TEXT,
    to_date       TEXT,
    completed     INTEGER DEFAULT 0,
    row_count     INTEGER DEFAULT 0,
    last_data_date TEXT,
    updated_at    TEXT,
    PRIMARY KEY (source, report_id, from_date, to_date)
);
