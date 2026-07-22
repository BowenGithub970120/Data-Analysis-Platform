-- ============================================================
-- P1-2 迁移: app_users 表 roles 双写清理
-- 日期: 2026-07-22
-- 说明:
--   app_users 表存在 roles 双写问题：
--   1. roles 列：JSONB 数组，存角色对象 [{roleCode, roleName}, ...]
--   2. role_id 列：UUID 外键 → roles 表（单角色）
--
--   改造方案（ADR-001）：
--   - 新建 sys_role_user 关联表（支持多对多）
--   - 将 roles JSON 数组拆解为 sys_role_user 行
--   - 删除 app_users.roles 列
--   - 保持 app_users.role_id 不变（向后兼容单角色场景）
--
-- 风险等级: HIGH — 影响用户角色查询、角色分配、权限判断
-- 执行策略: 事务内执行，失败自动回滚
-- 回滚方案: 从 sys_role_user 重建 roles JSONB 列
-- ============================================================

BEGIN;

-- ============================================================
-- 阶段 0: 迁移前检查
-- ============================================================

-- 确认 roles 列存在
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'app_users' AND column_name = 'roles'
    ) THEN
        RAISE EXCEPTION 'roles 列不存在，可能已迁移过，请检查';
    END IF;
END $$;

-- ============================================================
-- 阶段 1: 创建 sys_role_user 关联表
-- ============================================================

-- 幂等创建：表已存在则跳过
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.tables
        WHERE table_name = 'sys_role_user'
    ) THEN
        CREATE TABLE sys_role_user (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            user_id UUID NOT NULL REFERENCES app_users(id) ON DELETE CASCADE,
            role_id UUID NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            -- 防止重复关联
            CONSTRAINT uq_sys_role_user UNIQUE (user_id, role_id)
        );

        -- 索引：按 user_id 查角色、按 role_id 查用户
        CREATE INDEX idx_sys_role_user_user_id ON sys_role_user(user_id);
        CREATE INDEX idx_sys_role_user_role_id ON sys_role_user(role_id);

        RAISE NOTICE 'sys_role_user 表已创建';
    ELSE
        RAISE NOTICE 'sys_role_user 表已存在，跳过创建';
    END IF;
END $$;

-- ============================================================
-- 阶段 2: 从 app_users.roles JSONB 迁移数据到 sys_role_user
-- ============================================================

-- 将 roles JSON 数组拆解为关联表行
-- roles 格式: [{"roleCode": "R_SUPER", "roleName": "超级管理员"}, ...]
-- 需要与 roles 表 JOIN，通过 role_code 匹配 role_id
DO $$
DECLARE
    _migrated_count INTEGER := 0;
BEGIN
    -- 如果 sys_role_user 已有数据，跳过迁移（幂等保护）
    IF EXISTS (SELECT 1 FROM sys_role_user LIMIT 1) THEN
        RAISE NOTICE 'sys_role_user 已有数据，跳过数据迁移';
        RETURN;
    END IF;

    INSERT INTO sys_role_user (user_id, role_id, created_at)
    SELECT
        au.id AS user_id,
        r.id AS role_id,
        COALESCE(au.updated_at, au.created_at, now()) AS created_at
    FROM app_users au
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE
            WHEN au.roles IS NULL THEN '[]'::jsonb
            WHEN jsonb_typeof(au.roles) = 'array' THEN au.roles
            ELSE '[]'::jsonb
        END
    ) AS role_elem
    INNER JOIN roles r ON r.role_code = (
        CASE
            WHEN jsonb_typeof(role_elem) = 'object'
                THEN role_elem->>'roleCode'
            WHEN jsonb_typeof(role_elem) = 'string'
                THEN role_elem #>> '{}'
            ELSE NULL
        END
    )
    WHERE
        -- 过滤无效数据
        r.role_code IS NOT NULL
        AND au.id IS NOT NULL
        -- 去重：避免重复插入
        AND NOT EXISTS (
            SELECT 1 FROM sys_role_user sru
            WHERE sru.user_id = au.id AND sru.role_id = r.id
        );

    GET DIAGNOSTICS _migrated_count = ROW_COUNT;
    RAISE NOTICE '已从 roles JSONB 迁移 % 条记录到 sys_role_user', _migrated_count;
END $$;

-- ============================================================
-- 阶段 3: 将 app_users.role_id 也同步到 sys_role_user
--   （如果 role_id 对应的角色尚未在 sys_role_user 中）
-- ============================================================

DO $$
DECLARE
    _synced_count INTEGER := 0;
BEGIN
    INSERT INTO sys_role_user (user_id, role_id, created_at)
    SELECT
        au.id AS user_id,
        au.role_id AS role_id,
        COALESCE(au.updated_at, au.created_at, now()) AS created_at
    FROM app_users au
    WHERE
        au.role_id IS NOT NULL
        AND NOT EXISTS (
            SELECT 1 FROM sys_role_user sru
            WHERE sru.user_id = au.id AND sru.role_id = au.role_id
        );

    GET DIAGNOSTICS _synced_count = ROW_COUNT;
    RAISE NOTICE '已从 role_id 同步 % 条记录到 sys_role_user', _synced_count;
END $$;

-- ============================================================
-- 阶段 4: 删除 app_users.roles 列（幂等）
-- ============================================================

ALTER TABLE app_users DROP COLUMN IF EXISTS roles;

-- ============================================================
-- 阶段 5: 迁移后验证
-- ============================================================

-- 验证 1: 确认 roles 列已删除
-- SELECT table_name, column_name FROM information_schema.columns
-- WHERE table_name = 'app_users' AND column_name = 'roles';
-- 应返回 0 行

-- 验证 2: 确认 sys_role_user 数据量合理
-- SELECT count(*) FROM sys_role_user;
-- 应有数据（如果原来 app_users.roles 有值）

-- 验证 3: 抽样检查 — 找几个用户验证角色关联
-- SELECT
--     au.user_name,
--     au.user_email,
--     au.role_id AS primary_role_id,
--     array_agg(r.role_code) AS all_role_codes
-- FROM app_users au
-- LEFT JOIN sys_role_user sru ON sru.user_id = au.id
-- LEFT JOIN roles r ON r.id = sru.role_id
-- GROUP BY au.id
-- LIMIT 10;

-- 验证 4: 确认 sys_role_user 无重复
-- SELECT user_id, role_id, count(*) AS cnt
-- FROM sys_role_user
-- GROUP BY user_id, role_id
-- HAVING count(*) > 1;
-- 应返回 0 行

COMMIT;

-- ============================================================
-- 回滚脚本（仅在紧急情况使用，不要执行此部分）
-- ============================================================

-- BEGIN;
-- -- 1. 恢复 roles 列
-- ALTER TABLE app_users ADD COLUMN IF NOT EXISTS roles JSONB;
--
-- -- 2. 从 sys_role_user 重建 roles JSONB
-- UPDATE app_users au
-- SET roles = (
--     SELECT jsonb_agg(
--         jsonb_build_object('roleCode', r.role_code, 'roleName', r.role_name)
--     )
--     FROM sys_role_user sru
--     JOIN roles r ON r.id = sru.role_id
--     WHERE sru.user_id = au.id
-- )
-- WHERE EXISTS (SELECT 1 FROM sys_role_user sru WHERE sru.user_id = au.id);
--
-- -- 3. 删除 sys_role_user 表
-- DROP TABLE IF EXISTS sys_role_user CASCADE;
-- COMMIT;
