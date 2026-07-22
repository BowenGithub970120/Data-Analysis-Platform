-- ============================================================
-- P1-1 迁移: ip_whitelist + app_users 时间字段统一
-- 日期: 2026-07-22
-- 说明: 统一时间字段为 created_at/updated_at，删除冗余的 create_time/update_time
--       与 P0 迁移不同，这两张表没有双写字段，需先 ADD COLUMN 再迁移数据
-- 执行顺序: 先 ip_whitelist（小表，低风险），再 app_users（核心表）
-- ============================================================

-- 备份检查（迁移前确认数据量）
-- SELECT count(*) FROM ip_whitelist;
-- SELECT count(*) FROM app_users;

-- ============================================================
-- 1. ip_whitelist 表（低风险先行验证）
-- 当前列: id, ip_address, user_email, description, enabled,
--         create_time, update_time, created_by, updated_by
-- ============================================================

-- Step 1: 添加新列 created_at / updated_at（如果尚不存在）
-- 使用 DO 块保证幂等性，列已存在则跳过
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'ip_whitelist' AND column_name = 'created_at'
    ) THEN
        ALTER TABLE ip_whitelist ADD COLUMN created_at TIMESTAMPTZ;
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'ip_whitelist' AND column_name = 'updated_at'
    ) THEN
        ALTER TABLE ip_whitelist ADD COLUMN updated_at TIMESTAMPTZ;
    END IF;
END $$;

-- Step 2: 数据迁移 — 将 create_time/update_time 值复制到 created_at/updated_at
UPDATE ip_whitelist
SET created_at = create_time
WHERE created_at IS NULL AND create_time IS NOT NULL;

UPDATE ip_whitelist
SET updated_at = update_time
WHERE updated_at IS NULL AND update_time IS NOT NULL;

-- Step 3: 验证数据一致性（可选）
-- SELECT id, create_time, created_at, update_time, updated_at FROM ip_whitelist;
-- SELECT count(*) FROM ip_whitelist WHERE created_at IS NULL AND create_time IS NOT NULL;
-- SELECT count(*) FROM ip_whitelist WHERE updated_at IS NULL AND update_time IS NOT NULL;

-- Step 4: 添加约束
ALTER TABLE ip_whitelist
  ALTER COLUMN created_at SET DEFAULT now(),
  ALTER COLUMN created_at SET NOT NULL,
  ALTER COLUMN updated_at SET DEFAULT now(),
  ALTER COLUMN updated_at SET NOT NULL;

-- Step 5: 删除旧列（幂等）
ALTER TABLE ip_whitelist
  DROP COLUMN IF EXISTS create_time,
  DROP COLUMN IF EXISTS update_time;

-- ============================================================
-- 2. app_users 表（核心表，影响用户 CRUD）
-- 当前列: id, user_name, user_email, user_phone, user_gender,
--         nick_name, avatar, address, dept_id, role_id, roles,
--         auth_user_id, status, des, remark, tags,
--         create_time, update_time
-- ============================================================

-- Step 1: 添加新列 created_at / updated_at（如果尚不存在）
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'app_users' AND column_name = 'created_at'
    ) THEN
        ALTER TABLE app_users ADD COLUMN created_at TIMESTAMPTZ;
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'app_users' AND column_name = 'updated_at'
    ) THEN
        ALTER TABLE app_users ADD COLUMN updated_at TIMESTAMPTZ;
    END IF;
END $$;

-- Step 2: 数据迁移 — 将 create_time/update_time 值复制到 created_at/updated_at
UPDATE app_users
SET created_at = create_time
WHERE created_at IS NULL AND create_time IS NOT NULL;

UPDATE app_users
SET updated_at = update_time
WHERE updated_at IS NULL AND update_time IS NOT NULL;

-- Step 3: 验证数据一致性（可选）
-- SELECT id, user_name, create_time, created_at, update_time, updated_at FROM app_users LIMIT 10;
-- SELECT count(*) FROM app_users WHERE created_at IS NULL AND create_time IS NOT NULL;
-- SELECT count(*) FROM app_users WHERE updated_at IS NULL AND update_time IS NOT NULL;

-- Step 4: 添加约束
ALTER TABLE app_users
  ALTER COLUMN created_at SET DEFAULT now(),
  ALTER COLUMN created_at SET NOT NULL,
  ALTER COLUMN updated_at SET DEFAULT now(),
  ALTER COLUMN updated_at SET NOT NULL;

-- Step 5: 删除旧列（幂等）
ALTER TABLE app_users
  DROP COLUMN IF EXISTS create_time,
  DROP COLUMN IF EXISTS update_time;

-- ============================================================
-- 迁移后验证
-- ============================================================

-- 验证 1: 确认旧列已删除
-- SELECT table_name, column_name FROM information_schema.columns
-- WHERE table_name IN ('ip_whitelist', 'app_users')
--   AND column_name IN ('create_time', 'update_time');
-- 应返回 0 行

-- 验证 2: 确认新列存在且非空
-- SELECT table_name, column_name, is_nullable, column_default
-- FROM information_schema.columns
-- WHERE table_name IN ('ip_whitelist', 'app_users')
--   AND column_name IN ('created_at', 'updated_at')
-- ORDER BY table_name, column_name;
-- 应返回 4 行，均为 NO + now()

-- 验证 3: 抽样数据完整性
-- SELECT 'ip_whitelist' AS tbl, count(*), count(created_at), count(updated_at)
--   FROM ip_whitelist
-- UNION ALL
-- SELECT 'app_users', count(*), count(created_at), count(updated_at)
--   FROM app_users;
-- count(created_at)/count(updated_at) 应与 count(*) 一致
