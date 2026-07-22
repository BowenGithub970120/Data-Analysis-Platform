-- ============================================================
-- P0 迁移: departments + sys_menu 字段双写清理
-- 日期: 2026-07-22
-- 说明: 统一时间字段为 created_at/updated_at，删除冗余的 create_time/update_time
-- ============================================================

-- 备份检查（迁移前确认数据量）
-- SELECT count(*) FROM departments;
-- SELECT count(*) FROM sys_menu;

-- ============================================================
-- 1. departments 表
-- ============================================================

-- Step 1: 数据迁移 — 将 create_time/update_time 值复制到 created_at/updated_at（如果为空）
UPDATE departments
SET created_at = create_time
WHERE created_at IS NULL AND create_time IS NOT NULL;

UPDATE departments
SET updated_at = update_time
WHERE updated_at IS NULL AND update_time IS NOT NULL;

-- Step 2: 验证数据一致性
-- SELECT count(*) FROM departments WHERE created_at IS NULL;

-- Step 3: 添加约束
ALTER TABLE departments
  ALTER COLUMN created_at SET DEFAULT now(),
  ALTER COLUMN created_at SET NOT NULL,
  ALTER COLUMN updated_at SET DEFAULT now(),
  ALTER COLUMN updated_at SET NOT NULL;

-- Step 4: 删除旧列
ALTER TABLE departments
  DROP COLUMN IF EXISTS create_time,
  DROP COLUMN IF EXISTS update_time;

-- ============================================================
-- 2. sys_menu 表
-- ============================================================

-- Step 1: 数据迁移
UPDATE sys_menu
SET created_at = create_time
WHERE created_at IS NULL AND create_time IS NOT NULL;

UPDATE sys_menu
SET updated_at = update_time
WHERE updated_at IS NULL AND update_time IS NOT NULL;

-- Step 2: 验证数据一致性
-- SELECT count(*) FROM sys_menu WHERE created_at IS NULL;

-- Step 3: 添加约束
ALTER TABLE sys_menu
  ALTER COLUMN created_at SET DEFAULT now(),
  ALTER COLUMN created_at SET NOT NULL,
  ALTER COLUMN updated_at SET DEFAULT now(),
  ALTER COLUMN updated_at SET NOT NULL;

-- Step 4: 删除旧列
ALTER TABLE sys_menu
  DROP COLUMN IF EXISTS create_time,
  DROP COLUMN IF EXISTS update_time;

-- ============================================================
-- 迁移后验证
-- ============================================================
-- SELECT column_name, data_type FROM information_schema.columns
-- WHERE table_name IN ('departments', 'sys_menu')
-- AND column_name LIKE '%time%' OR column_name LIKE '%_at%'
-- ORDER BY table_name, column_name;
