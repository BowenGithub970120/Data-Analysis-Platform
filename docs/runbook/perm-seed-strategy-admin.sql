-- =============================================================================
-- 量化策略域写权限授权 seed（2026-11-02）
-- =============================================================================
-- 目的
--   把「量化分析 → 策略研究」的 7 个按钮权限授予 R_ADMIN，
--   使前端按钮门控（AuthButton / v-auth）与后端端点门控（@require_perm_async）
--   在同一套权限码上对齐。
--
-- 背景（为什么需要这份 SQL）
--   · 后端 /api/strategy/* 的 8 个写端点已挂 @require_perm_async("quant-analysis:strategy:*")；
--   · 前端按钮用同一套码做可见性判定（config-quant.ts + AuthButton）；
--   · 但 Supabase 的 sys_role_button_permissions 表**当前是空的**（实测 0 行），
--     前端授权页也没法用 anon key 写入（RLS 拒绝，INSERT → 401）。
--   → 授权数据必须由**具备写权限的角色**（service_role key / Dashboard SQL）落一次。
--
-- 执行方式（二选一）
--   1. Supabase Dashboard → SQL Editor → 粘贴本文件 → Run
--   2. psql / supabase db execute（本文件是纯幂等 SQL，无外部依赖）
--
-- 幂等性
--   ON CONFLICT (role_id, button_key) DO NOTHING —— 重复执行安全。
--
-- 说明
--   · 后端另有一层**代码内角色基线**（backend/src/shared/core/permissions.py
--     的 PERM_ROLE_GRANTS），R_ADMIN 无需本 SQL 也能通过后端判定；
--     本 SQL 的作用是让**前端按钮**也放行（前后端同时可见才可用）。
--   · R_SUPER 由 SUPER_ROLE_CODES 恒放行，无需授权行。
--   · R_USER 按产品设计（前端 BUTTON_PERMISSION_ROLE_MAPPINGS：
--     quant-analysis → ['R_SUPER','R_ADMIN']）不授予本域任何写权限。
-- =============================================================================

INSERT INTO public.sys_role_button_permissions (role_id, button_key)
SELECT
    r.id,
    b.button_key
FROM public.roles r
CROSS JOIN (
    VALUES
        ('quant-analysis:strategy:add'),      -- 新建策略
        ('quant-analysis:strategy:edit'),     -- 编辑策略 / 生命周期推进
        ('quant-analysis:strategy:delete'),   -- 删除策略
        ('quant-analysis:strategy:save'),     -- 保存策略 / 另存新版本
        ('quant-analysis:strategy:version'),  -- 历史版本 / 回滚 / 删除版本 / 版本对比
        ('quant-analysis:strategy:backtest'), -- 进入回测
        ('quant-analysis:strategy:export')    -- 导出
) AS b(button_key)
WHERE r.role_code = 'R_ADMIN'
ON CONFLICT (role_id, button_key) DO NOTHING;

-- ── 校验（可选，单独执行）────────────────────────────────────────────────────
-- SELECT r.role_code, p.button_key
-- FROM public.sys_role_button_permissions p
-- JOIN public.roles r ON r.id = p.role_id
-- WHERE p.button_key LIKE 'quant-analysis:strategy:%'
-- ORDER BY r.role_code, p.button_key;
