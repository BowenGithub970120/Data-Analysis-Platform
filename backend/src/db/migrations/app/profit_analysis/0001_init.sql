-- app/profit_analysis 初始 schema（0001）
--
-- 来源：实库 sqlite_master 逐字捕获（2026-09-26，G04 全量）。
-- 已验证：对空库 apply 后与实库逐项一致（见提交说明）。
--
-- ⚠️ 命名规范说明（2026-10-03 数据库审计标记）：
--   本库存在两套命名体系的表，是历史遗留的重复设计：
--
--   【在用表】business_records / drafts（camelCase 列名）
--     - 代码引用：backend/src/apps/business/infrastructure/repositories.py
--     - SQLiteBusinessRecordRepository → business_records
--     - SQLiteDraftRepository → drafts
--     - 列名风格：userId, userEmail, userName, businessData, createTime, updateTime
--     - 状态：生产在用，drafts 表有数据，business_records 当前 0 行
--
--   【废弃/未启用】profit_records（snake_case 列名）
--     - 设计目标：统一 snake_case 命名规范的新版表
--     - 列名风格：user_id, user_email, user_name, business_data, created_at, updated_at
--     - 状态：未被任何代码引用，表内无数据，保留供未来迁移使用
--     - ⚠️ 不要直接删除此表：迁移完成前需要保留作为目标 schema 参考
--
--   【建议】：
--     1. 新功能统一使用 snake_case 命名（项目 ORM 模型的标准）
--     2. 择机将 business_records/drafts 迁移到 snake_case 版本
--     3. 迁移完成后再删除 camelCase 旧表

-- ============================================================
-- 废弃/未启用表：profit_records（snake_case 新版设计，待迁移）
-- ============================================================
CREATE TABLE profit_records (
      id          INTEGER PRIMARY KEY AUTOINCREMENT,
      user_id     TEXT NOT NULL,
      user_email  TEXT,
      user_name   TEXT,
      business_data TEXT NOT NULL,
      created_at  TEXT NOT NULL,
      updated_at  TEXT NOT NULL
    );

-- ============================================================
-- 在用表：business_records（camelCase 旧版，生产在用）
-- ============================================================
CREATE TABLE business_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                userId TEXT NOT NULL,
                userEmail TEXT,
                userName TEXT,
                businessData TEXT,
                createTime TEXT NOT NULL,
                updateTime TEXT NOT NULL
            );

-- ============================================================
-- 在用表：drafts（camelCase 旧版，生产在用）
-- ============================================================
CREATE TABLE drafts (
                userId TEXT PRIMARY KEY,
                email TEXT,
                draftData TEXT,
                currentStep INTEGER DEFAULT 0,
                updateTime TEXT NOT NULL
            );

CREATE INDEX idx_profit_records_user_id ON profit_records(user_id);
