-- app/profit_analysis 初始 schema（0001）
--
-- 来源：实库 sqlite_master 逐字捕获（2026-09-26，G04 全量）。
-- 已验证：对空库 apply 后与实库逐项一致（见提交说明）。

CREATE TABLE profit_records (
      id          INTEGER PRIMARY KEY AUTOINCREMENT,
      user_id     TEXT NOT NULL,
      user_email  TEXT,
      user_name   TEXT,
      business_data TEXT NOT NULL,
      created_at  TEXT NOT NULL,
      updated_at  TEXT NOT NULL
    );

CREATE TABLE business_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                userId TEXT NOT NULL,
                userEmail TEXT,
                userName TEXT,
                businessData TEXT,
                createTime TEXT NOT NULL,
                updateTime TEXT NOT NULL
            );

CREATE TABLE drafts (
                userId TEXT PRIMARY KEY,
                email TEXT,
                draftData TEXT,
                currentStep INTEGER DEFAULT 0,
                updateTime TEXT NOT NULL
            );

CREATE INDEX idx_profit_records_user_id ON profit_records(user_id);
