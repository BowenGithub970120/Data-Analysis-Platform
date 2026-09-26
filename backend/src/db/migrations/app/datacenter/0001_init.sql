-- app/datacenter 初始 schema（0001）
--
-- 来源：实库 sqlite_master 逐字捕获（2026-09-26，G04 全量）。
-- 已验证：对空库 apply 后与实库逐项一致（见提交说明）。

CREATE TABLE data_sources (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                type TEXT NOT NULL,
                config TEXT,
                description TEXT,
                ownerId TEXT NOT NULL,
                isActive INTEGER DEFAULT 1,
                lastSyncTime TEXT,
                createTime TEXT NOT NULL,
                updateTime TEXT NOT NULL
            );

CREATE TABLE data_tables (
                id TEXT PRIMARY KEY,
                sourceId TEXT NOT NULL,
                name TEXT NOT NULL,
                schemaName TEXT,
                columns TEXT,
                rowCount INTEGER DEFAULT 0,
                sizeBytes INTEGER DEFAULT 0,
                status TEXT DEFAULT 'active',
                lastAnalyzed TEXT,
                createTime TEXT NOT NULL,
                updateTime TEXT NOT NULL
            );

CREATE TABLE data_sync_tasks (
                id TEXT PRIMARY KEY,
                sourceId TEXT NOT NULL,
                tableName TEXT NOT NULL,
                syncConfig TEXT,
                status TEXT DEFAULT 'pending',
                recordsSynced INTEGER DEFAULT 0,
                errorMessage TEXT,
                startTime TEXT,
                endTime TEXT,
                createTime TEXT NOT NULL,
                updateTime TEXT NOT NULL
            );

CREATE INDEX idx_sources_owner ON data_sources(ownerId);

CREATE INDEX idx_sources_name ON data_sources(name);

CREATE INDEX idx_tables_source ON data_tables(sourceId);

CREATE INDEX idx_tasks_source ON data_sync_tasks(sourceId);

CREATE INDEX idx_tasks_status ON data_sync_tasks(status);
