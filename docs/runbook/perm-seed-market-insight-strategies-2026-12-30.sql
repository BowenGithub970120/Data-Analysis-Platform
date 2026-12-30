-- =============================================================================
-- 市场洞察 / 策略因子 两域写权限登记 seed（2026-12-30）
-- =============================================================================
-- 目的
--   把 perm_lint 新增违规清理后补挂的 21 个写端点权限码登记进 iam_permissions，
--   使「代码 registry」与「DB 权限清单」两侧一致（前端授权页 / sync_perm_registry
--   的比对基线都读这张表）。
--
-- 背景（本批为什么需要这份 SQL）
--   · 2026-12-30 实测：scripts/perm_lint.py --strict 报「存量豁免 224 / 新增违规 21」，
--     21 条集中在 4 个 router（market_insight 的 core_data_router 6 条 +
--     execution_state_router 3 条、strategies 的 factor_analysis_advanced_router 6 条 +
--     factor_analysis_core_router 6 条）。
--   · 这两域此前在 PERM_REGISTRY（backend/src/shared/core/permissions.py）里
--     **一个 key 都没有** → 本批新建两个域分组 + 21 条 key + 对应装饰器。
--   · 装饰器一旦挂上且 key 已注册：非 super 角色若无授权行 → 403。
--     依据 owner 既有决策「R_SUPER 全放开、其他角色不给，先不改保持现状」，
--     本 SQL **不写 sys_role_button_permissions**：
--       · R_SUPER 由 SUPER_ROLE_CODES 恒放行，无需授权行（见 perm-seed-strategy-admin.sql 说明）；
--       · 其他角色维持现状（不新增）→ 这 21 个管理类端点对它们返回 403。
--     若将来要给 R_ADMIN 开放，把文末「可选段」取消注释即可（幂等）。
--
-- 执行方式（二选一）
--   1. Supabase Dashboard → SQL Editor → 粘贴本文件 → Run
--   2. 具备 service_role 的环境：python scripts/sync_perm_registry.py --write-sql <path>
--      （注：该脚本当前 --apply 模式未实现，需 service_role key）
--
-- 执行前必做（写操作前置，铁律）
--   1. 只读快照 iam_permissions 与 sys_role_button_permissions 两表全量：
--      SELECT * FROM public.iam_permissions;
--      SELECT * FROM public.sys_role_button_permissions;
--      （存档到桌面备份区，与本文件同批）
--   2. 生成回滚 SQL：
--      DELETE FROM public.iam_permissions WHERE code IN ( ... 本文件涉及的 21 个 code ... );
--
-- 幂等性
--   ON CONFLICT (code) DO UPDATE —— 重复执行安全（只更新元数据，不产生重复行）。
-- =============================================================================

INSERT INTO public.iam_permissions (code, name, domain, resource, action, method)
VALUES
    -- ── market_insight（市场洞察）：数据源与运行配置属管理类操作 ──────────────
    ('market_insight:source:upload',           '市场洞察-数据源上传',       'market_insight', 'source',          'upload', 'POST'),
    ('market_insight:source:analyze',          '市场洞察-数据源解析',       'market_insight', 'source',          'analyze', 'POST'),
    ('market_insight:source-config:update',    '市场洞察-目标配置更新',     'market_insight', 'source-config',   'update', 'POST'),
    ('market_insight:runtime-config:save',     '市场洞察-运行配置保存',     'market_insight', 'runtime-config', 'save', 'POST'),
    ('market_insight:forecast-version:save',   '市场洞察-预测版本保存',     'market_insight', 'forecast-version', 'save', 'POST'),
    ('market_insight:forecast-version:delete', '市场洞察-预测版本删除',     'market_insight', 'forecast-version', 'delete', 'DELETE'),
    ('market_insight:training-status:clear',   '市场洞察-训练状态清理',     'market_insight', 'training-status', 'clear', 'POST'),
    ('market_insight:user-state:save',         '市场洞察-用户状态保存',     'market_insight', 'user-state',      'save', 'POST'),
    ('market_insight:user-state:clear',        '市场洞察-用户状态清理',     'market_insight', 'user-state',      'clear', 'DELETE'),
    -- ── strategies（策略/因子分析）───────────────────────────────────────────
    ('strategies:factor-robustness:analyze',  '策略-稳健性分析',           'strategies', 'factor-robustness',  'analyze', 'POST'),
    ('strategies:factor-clustering:analyze',   '策略-聚类分析',             'strategies', 'factor-clustering',   'analyze', 'POST'),
    ('strategies:factor-attribution:analyze', '策略-归因分析',             'strategies', 'factor-attribution',  'analyze', 'POST'),
    ('strategies:factor-lifecycle:analyze',   '策略-生命周期分析',         'strategies', 'factor-lifecycle',    'analyze', 'POST'),
    ('strategies:factor-bootstrap:analyze',   '策略-Bootstrap 分析',       'strategies', 'factor-bootstrap',    'analyze', 'POST'),
    ('strategies:factor-event-study:analyze', '策略-事件研究分析',         'strategies', 'factor-event-study',  'analyze', 'POST'),
    ('strategies:factor-suitability:check',    '策略-因子适用性检查',       'strategies', 'factor-suitability',  'check', 'POST'),
    ('strategies:factor-loadings:get',         '策略-因子载荷获取',         'strategies', 'factor-loadings',     'get', 'POST'),
    ('strategies:factor-score:calc',           '策略-因子评分计算',         'strategies', 'factor-score',        'calc', 'POST'),
    ('strategies:factor-cost:analyze',         '策略-因子成本分析',         'strategies', 'factor-cost',         'analyze', 'POST'),
    ('strategies:factor-batch-scan:scan',      '策略-因子批量扫描',         'strategies', 'factor-batch-scan',   'scan', 'POST'),
    ('strategies:factor-unified:analyze',      '策略-因子统一分析',         'strategies', 'factor-unified',      'analyze', 'POST')
ON CONFLICT (code) DO UPDATE SET
    name     = EXCLUDED.name,
    domain   = EXCLUDED.domain,
    resource = EXCLUDED.resource,
    action   = EXCLUDED.action,
    method   = EXCLUDED.method;

-- ── 核对（执行后跑这一条，应返回 21）─────────────────────────────────────────
-- SELECT count(*) FROM public.iam_permissions
--  WHERE code IN (
--    'market_insight:source:upload','market_insight:source:analyze',
--    'market_insight:source-config:update','market_insight:runtime-config:save',
--    'market_insight:forecast-version:save','market_insight:forecast-version:delete',
--    'market_insight:training-status:clear','market_insight:user-state:save',
--    'market_insight:user-state:clear','strategies:factor-robustness:analyze',
--    'strategies:factor-clustering:analyze','strategies:factor-attribution:analyze',
--    'strategies:factor-lifecycle:analyze','strategies:factor-bootstrap:analyze',
--    'strategies:factor-event-study:analyze','strategies:factor-suitability:check',
--    'strategies:factor-loadings:get','strategies:factor-score:calc',
--    'strategies:factor-cost:analyze','strategies:factor-batch-scan:scan',
--    'strategies:factor-unified:analyze');

-- =============================================================================
-- 可选段（默认不执行）：若 owner 决定给 R_ADMIN 开放这 21 个端点，删除下面的
-- 注释符再跑。R_SUPER 无需授权行（SUPER_ROLE_CODES 恒放行），故不在此列。
-- =============================================================================
-- INSERT INTO public.sys_role_button_permissions (role_id, button_key)
-- SELECT r.id, v.code
-- FROM public.roles r
-- CROSS JOIN (VALUES
--     ('market_insight:source:upload'),('market_insight:source:analyze'),
--     ('market_insight:source-config:update'),('market_insight:runtime-config:save'),
--     ('market_insight:forecast-version:save'),('market_insight:forecast-version:delete'),
--     ('market_insight:training-status:clear'),('market_insight:user-state:save'),
--     ('market_insight:user-state:clear'),('strategies:factor-robustness:analyze'),
--     ('strategies:factor-clustering:analyze'),('strategies:factor-attribution:analyze'),
--     ('strategies:factor-lifecycle:analyze'),('strategies:factor-bootstrap:analyze'),
--     ('strategies:factor-event-study:analyze'),('strategies:factor-suitability:check'),
--     ('strategies:factor-loadings:get'),('strategies:factor-score:calc'),
--     ('strategies:factor-cost:analyze'),('strategies:factor-batch-scan:scan'),
--     ('strategies:factor-unified:analyze')
-- ) AS v(code)
-- WHERE r.role_code = 'R_ADMIN'
-- ON CONFLICT (role_id, button_key) DO NOTHING;
