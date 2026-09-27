-- cattle_global/cattle_australia fetch_state_v2 建表（Q3 v1->v2 迁移 · 阶段三）
--
-- 建表权收归 migrations/（ADR-036）：运行期不再 CREATE TABLE fetch_state_v2。
-- 部署期由 backend/scripts/migrate.py --apply 执行（默认 dry-run）。
-- cattle_australia.db 内所有源（australia_abs / australia_mla）共用本表，
-- 按 (source, report_id, from_date, to_date) 区分窗口。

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
