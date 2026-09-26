-- app/iam 初始 schema（0001）
--
-- 来源：实库 sqlite_master 逐字捕获（2026-09-26，G04 全量）。
-- 已验证：对空库 apply 后与实库逐项一致（见提交说明）。

CREATE TABLE iam_field_perms (
                id TEXT PRIMARY KEY,
                resource TEXT NOT NULL,
                field_name TEXT NOT NULL,
                field_label TEXT DEFAULT '',
                role_id TEXT NOT NULL,
                perm_type INTEGER DEFAULT 2,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(resource, field_name, role_id)
            );

CREATE TABLE iam_users (
                id TEXT PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                is_active INTEGER DEFAULT 1,
                is_superuser INTEGER DEFAULT 0,
                roles TEXT DEFAULT '[]',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                last_login TEXT
            );

CREATE TABLE iam_roles (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                code TEXT UNIQUE NOT NULL,
                description TEXT,
                permissions TEXT DEFAULT '[]',
                is_system INTEGER DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

CREATE TABLE iam_permissions (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                code TEXT UNIQUE NOT NULL,
                description TEXT,
                resource TEXT,
                action TEXT,
                scope TEXT DEFAULT 'own',
                is_system INTEGER DEFAULT 0,
                created_at TEXT NOT NULL
            );
