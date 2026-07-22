-- ============================================================
-- P1 迁移: sys_role_menu + attachment + roles 时间字段统一
-- 日期: 2026-07-22
-- 说明: 统一时间字段为 created_at/updated_at，删除冗余的 create_time/update_time
--       三张表均无双写字段，需先 ADD COLUMN 再迁移数据
-- 执行顺序: sys_role_menu → attachment → roles（风险从低到高）
-- ============================================================

-- 备份检查（迁移前确认数据量）
-- SELECT count(*) FROM sys_role_menu;
-- SELECT count(*) FROM attachment;
-- SELECT count(*) FROM roles;

-- ============================================================
-- 1. sys_role_menu 表（最低风险，无前端引用）
-- 当前列: id, role_id, menu_id, create_time
-- 注意: 该表只有 create_time，没有 update_time！
-- ============================================================

-- Step 1: 添加新列 created_at（如果尚不存在）
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'sys_role_menu' AND column_name = 'created_at'
    ) THEN
        ALTER TABLE sys_role_menu ADD COLUMN created_at TIMESTAMPTZ;
    END IF;
END $$;

-- Step 2: 数据迁移 — 将 create_time 值复制到 created_at
UPDATE sys_role_menu
SET created_at = create_time
WHERE created_at IS NULL AND create_time IS NOT NULL;

-- Step 3: 验证数据一致性（可选）
-- SELECT id, create_time, created_at FROM sys_role_menu LIMIT 10;
-- SELECT count(*) FROM sys_role_menu WHERE created_at IS NULL AND create_time IS NOT NULL;

-- Step 4: 添加约束
ALTER TABLE sys_role_menu
  ALTER COLUMN created_at SET DEFAULT now(),
  ALTER COLUMN created_at SET NOT NULL;

-- Step 5: 删除旧列（幂等）
ALTER TABLE sys_role_menu
  DROP COLUMN IF EXISTS create_time;

-- ============================================================
-- 2. attachment 表（低风险，无前端引用）
-- 当前列: id, ..., create_time, update_time
-- 注意: 与 attachments（复数）表区分，后者已使用 created_at/updated_at
-- ============================================================

-- Step 1: 添加新列 created_at / updated_at（如果尚不存在）
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'attachment' AND column_name = 'created_at'
    ) THEN
        ALTER TABLE attachment ADD COLUMN created_at TIMESTAMPTZ;
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'attachment' AND column_name = 'updated_at'
    ) THEN
        ALTER TABLE attachment ADD COLUMN updated_at TIMESTAMPTZ;
    END IF;
END $$;

-- Step 2: 数据迁移 — 将 create_time/update_time 值复制到 created_at/updated_at
UPDATE attachment
SET created_at = create_time
WHERE created_at IS NULL AND create_time IS NOT NULL;

UPDATE attachment
SET updated_at = update_time
WHERE updated_at IS NULL AND update_time IS NOT NULL;

-- Step 3: 验证数据一致性（可选）
-- SELECT id, create_time, created_at, update_time, updated_at FROM attachment LIMIT 10;
-- SELECT count(*) FROM attachment WHERE created_at IS NULL AND create_time IS NOT NULL;
-- SELECT count(*) FROM attachment WHERE updated_at IS NULL AND update_time IS NOT NULL;

-- Step 4: 添加约束
ALTER TABLE attachment
  ALTER COLUMN created_at SET DEFAULT now(),
  ALTER COLUMN created_at SET NOT NULL,
  ALTER COLUMN updated_at SET DEFAULT now(),
  ALTER COLUMN updated_at SET NOT NULL;

-- Step 5: 删除旧列（幂等）
ALTER TABLE attachment
  DROP COLUMN IF EXISTS create_time,
  DROP COLUMN IF EXISTS update_time;

-- ============================================================
-- 3. roles 表（中风险，前端有引用，将并行修改）
-- 当前列: id, role_code, role_name, ..., create_time, update_time
-- 注意: 前端引用了 create_time/update_time，需与前端修改同步上线
-- ============================================================

-- Step 1: 添加新列 created_at / updated_at（如果尚不存在）
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'roles' AND column_name = 'created_at'
    ) THEN
        ALTER TABLE roles ADD COLUMN created_at TIMESTAMPTZ;
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'roles' AND column_name = 'updated_at'
    ) THEN
        ALTER TABLE roles ADD COLUMN updated_at TIMESTAMPTZ;
    END IF;
END $$;

-- Step 2: 数据迁移 — 将 create_time/update_time 值复制到 created_at/updated_at
UPDATE roles
SET created_at = create_time
WHERE created_at IS NULL AND create_time IS NOT NULL;

UPDATE roles
SET updated_at = update_time
WHERE updated_at IS NULL AND update_time IS NOT NULL;

-- Step 3: 验证数据一致性（可选）
-- SELECT id, role_code, create_time, created_at, update_time, updated_at FROM roles LIMIT 10;
-- SELECT count(*) FROM roles WHERE created_at IS NULL AND create_time IS NOT NULL;
-- SELECT count(*) FROM roles WHERE updated_at IS NULL AND update_time IS NOT NULL;

-- Step 4: 添加约束
ALTER TABLE roles
  ALTER COLUMN created_at SET DEFAULT now(),
  ALTER COLUMN created_at SET NOT NULL,
  ALTER COLUMN updated_at SET DEFAULT now(),
  ALTER COLUMN updated_at SET NOT NULL;

-- Step 5: 删除旧列（幂等）
ALTER TABLE roles
  DROP COLUMN IF EXISTS create_time,
  DROP COLUMN IF EXISTS update_time;

-- ============================================================
-- 迁移后验证
-- ============================================================

-- 验证 1: 确认旧列已删除
-- SELECT table_name, column_name FROM information_schema.columns
-- WHERE table_name IN ('sys_role_menu', 'attachment', 'roles')
--   AND column_name IN ('create_time', 'update_time');
-- 应返回 0 行

-- 验证 2: 确认新列存在且非空
-- SELECT table_name, column_name, is_nullable, column_default
-- FROM information_schema.columns
-- WHERE table_name IN ('sys_role_menu', 'attachment', 'roles')
--   AND column_name IN ('created_at', 'updated_at')
-- ORDER BY table_name, column_name;
-- 应返回 5 行（sys_role_menu 只有 created_at），均为 NO + now()

-- 验证 3: 抽样数据完整性
-- SELECT 'sys_role_menu' AS tbl, count(*), count(created_at) FROM sys_role_menu
-- UNION ALL
-- SELECT 'attachment', count(*), count(created_at) FROM attachment
-- UNION ALL
-- SELECT 'attachment', count(*), count(updated_at) FROM attachment
-- UNION ALL
-- SELECT 'roles', count(*), count(created_at) FROM roles
-- UNION ALL
-- SELECT 'roles', count(*), count(updated_at) FROM roles;
-- 各 count(created_at)/count(updated_at) 应与 count(*) 一致

-- 验证 4: attachment 表与 attachments（复数）表对比确认
-- SELECT table_name, column_name FROM information_schema.columns
-- WHERE table_name IN ('attachment', 'attachments')
--   AND column_name IN ('create_time', 'update_time', 'created_at', 'updated_at')
-- ORDER BY table_name, column_name;
-- attachments 表应只有 created_at/updated_at（不受影响）
-- attachment 表迁移后应只有 created_at/updated_at
