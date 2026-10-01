-- app/iam 增量 schema（0002）
--
-- C3 业务 DDL 收口：iam_fields 此前没有 migration 接管（0001 仅覆盖
-- iam_users / iam_roles / iam_permissions / iam_field_perms 四张），
-- 其内联 CREATE TABLE 散落在 src/apps/iam/infrastructure/repositories.py
-- 的 SQLiteFieldRepository._init_db()。本文件补齐该表定义，使 iam.db 的
-- schema 完全由 migrations 独占。
--
-- 列定义逐字捕获自 repositories.py:742 内联 DDL（2026-09-29 C3 收口）。

CREATE TABLE iam_fields (
    id TEXT PRIMARY KEY,
    resource TEXT NOT NULL,
    name TEXT NOT NULL,
    label TEXT NOT NULL,
    data_type TEXT DEFAULT 'string',
    is_required INTEGER DEFAULT 0,
    is_system INTEGER DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
