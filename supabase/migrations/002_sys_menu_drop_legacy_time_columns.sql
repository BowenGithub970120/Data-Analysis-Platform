-- ============================================================
-- Migration: sys_menu — 清理双写字段，统一到 created_at/updated_at
-- 执行环境: Supabase Dashboard → SQL Editor
-- 备份数据: SELECT * FROM sys_menu; (59 rows as of 2026-07-21)
-- 前置条件: 确认 create_time/created_at 和 update_time/updated_at 数据一致
-- ============================================================

-- Step 0: 备份确认（可选，执行前取消注释确认数据）
-- SELECT id, create_time, created_at, update_time, updated_at FROM sys_menu;

-- Step 1: 数据迁移（安全兜底：将旧字段数据同步到新字段）
UPDATE sys_menu SET created_at = create_time WHERE created_at IS NULL AND create_time IS NOT NULL;
UPDATE sys_menu SET updated_at = update_time WHERE updated_at IS NULL AND update_time IS NOT NULL;

-- Step 2: 添加约束
ALTER TABLE sys_menu ALTER COLUMN created_at SET DEFAULT now();
ALTER TABLE sys_menu ALTER COLUMN created_at SET NOT NULL;
ALTER TABLE sys_menu ALTER COLUMN updated_at SET DEFAULT now();
ALTER TABLE sys_menu ALTER COLUMN updated_at SET NOT NULL;

-- Step 3: 删除旧列
ALTER TABLE sys_menu DROP COLUMN IF EXISTS create_time;
ALTER TABLE sys_menu DROP COLUMN IF EXISTS update_time;

-- 验证
-- SELECT id, created_at, updated_at FROM sys_menu;
