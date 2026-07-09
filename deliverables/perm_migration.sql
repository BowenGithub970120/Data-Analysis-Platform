-- =============================================================================
-- perm_migration.sql — 角色权限系统迁移脚本
-- =============================================================================
-- 用途：
--   1) 创建 iam_permissions 表（权限注册表）
--   2) 创建 sys_role_button_permissions 表（角色→按钮权限）
--   3) 全量 perm_key 幂等插入（来源：src/config/modules/button-permissions.ts）
--   4) 触发器：sys_role_button_permissions 写入时同步 app_users.roles
--
-- 执行方式：
--   psql $SUPABASE_DB_URL -f deliverables/perm_migration.sql
--   或在 Supabase SQL Editor 中直接粘贴执行
--
-- 幂等性：所有 INSERT 使用 ON CONFLICT DO UPDATE / DO NOTHING，可重复执行。
-- =============================================================================

BEGIN;

-- ─── 1. iam_permissions 表（权限注册表） ─────────────────────────────────────
CREATE TABLE IF NOT EXISTS iam_permissions (
    id         BIGSERIAL PRIMARY KEY,
    code       TEXT NOT NULL UNIQUE,
    name       TEXT NOT NULL DEFAULT '',
    domain     TEXT NOT NULL,
    resource   TEXT NOT NULL,
    action     TEXT NOT NULL,
    method     TEXT NOT NULL DEFAULT 'POST',
    path       TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_iam_permissions_domain  ON iam_permissions(domain);
CREATE INDEX IF NOT EXISTS idx_iam_permissions_code    ON iam_permissions(code);
CREATE INDEX IF NOT EXISTS idx_iam_permissions_action  ON iam_permissions(action);

-- updated_at 自动更新
CREATE OR REPLACE FUNCTION set_updated_at() RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_iam_permissions_updated_at ON iam_permissions;
CREATE TRIGGER trg_iam_permissions_updated_at
BEFORE UPDATE ON iam_permissions
FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ─── 2. sys_role_button_permissions 表（角色→按钮权限） ─────────────────────
-- 已存在于既有角色 UI 中，本脚本只确保 schema 一致
CREATE TABLE IF NOT EXISTS sys_role_button_permissions (
    id          BIGSERIAL PRIMARY KEY,
    role_id     UUID NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
    button_key  TEXT NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(role_id, button_key)
);

CREATE INDEX IF NOT EXISTS idx_sys_role_btn_perm_role     ON sys_role_button_permissions(role_id);
CREATE INDEX IF NOT EXISTS idx_sys_role_btn_perm_btn_key  ON sys_role_button_permissions(button_key);

-- ─── 3. 全量 perm_key 幂等插入 ──────────────────────────────────────────────
-- 数据源：src/config/modules/button-permissions.ts（前端配置）
-- 注：当前后端 148 个写接口尚未挂 @require_perm 装饰器，
--     接入后会从装饰器自动生成新 perm_key
--     来源脚本：scripts/sync_perm_registry.py --write-sql
-- ---------------------------------------------------------------------

INSERT INTO iam_permissions (code, name, domain, resource, action, method) VALUES
  -- article 域
  ('article:add',              '新增文章',     'article', 'article', 'add',              'POST'),
  ('article:edit',             '编辑文章',     'article', 'article', 'edit',             'PUT'),
  ('article:delete',           '删除文章',     'article', 'article', 'delete',           'DELETE'),
  ('article:export',           '导出 PDF',     'article', 'article', 'export',           'POST'),
  ('article:category:add',     '新增分类',     'article', 'category', 'add',             'POST'),
  ('article:category:edit',    '编辑分类',     'article', 'category', 'edit',            'PUT'),
  ('article:category:delete',  '删除分类',     'article', 'category', 'delete',          'DELETE'),
  ('article:tag:add',          '新增标签',     'article', 'tag', 'add',                   'POST'),
  ('article:tag:edit',         '编辑标签',     'article', 'tag', 'edit',                  'PUT'),
  ('article:tag:delete',       '删除标签',     'article', 'tag', 'delete',                'DELETE'),
  ('article:recycle:clear',    '清空回收站',   'article', 'recycle', 'clear',            'POST'),
  ('article:recycle:restore',  '恢复文章',     'article', 'recycle', 'restore',          'POST'),
  ('article:recycle:delete',   '永久删除',     'article', 'recycle', 'delete',           'DELETE'),

  -- system 域 - role
  ('system:role:add',         '新增角色',     'system', 'role', 'add',                    'POST'),
  ('system:role:edit',        '编辑角色',     'system', 'role', 'edit',                   'PUT'),
  ('system:role:delete',      '删除角色',     'system', 'role', 'delete',                 'DELETE'),
  ('system:role:assign_menu', '分配菜单',     'system', 'role', 'assignMenu',             'POST'),
  ('system:role:assign_button','分配按钮',    'system', 'role', 'assignButton',           'POST'),
  ('system:role:assign_user', '分配用户',     'system', 'role', 'assignUser',             'POST'),
  ('system:role:operation',   '操作列',       'system', 'role', 'operation',              'GET'),

  -- system 域 - user
  ('system:user:add',         '新增用户',     'system', 'user', 'add',                    'POST'),
  ('system:user:edit',        '编辑用户',     'system', 'user', 'edit',                   'PUT'),
  ('system:user:delete',      '删除用户',     'system', 'user', 'delete',                 'DELETE'),
  ('system:user:resetPassword','重置密码',    'system', 'user', 'resetPassword',          'POST'),
  ('system:user:operation',   '操作列',       'system', 'user', 'operation',              'GET'),

  -- system 域 - menu
  ('system:menu:add',         '添加菜单',     'system', 'menu', 'add',                    'POST'),
  ('system:menu:edit',        '编辑菜单',     'system', 'menu', 'edit',                   'PUT'),
  ('system:menu:delete',      '删除菜单',     'system', 'menu', 'delete',                 'DELETE'),
  ('system:menu:sync',        '同步菜单',     'system', 'menu', 'sync',                   'POST'),
  ('system:menu:operation',   '操作列',       'system', 'menu', 'operation',              'GET'),

  -- system 域 - dept
  ('system:dept:add',         '新增部门',     'system', 'dept', 'add',                    'POST'),
  ('system:dept:edit',        '编辑部门',     'system', 'dept', 'edit',                   'PUT'),
  ('system:dept:delete',      '删除部门',     'system', 'dept', 'delete',                 'DELETE'),
  ('system:dept:operation',   '操作列',       'system', 'dept', 'operation',              'GET'),

  -- system 域 - notification
  ('system:notification:add',    '发布通知',  'system', 'notification', 'add',           'POST'),
  ('system:notification:edit',   '编辑通知',  'system', 'notification', 'edit',          'PUT'),
  ('system:notification:delete', '删除通知',  'system', 'notification', 'delete',        'DELETE'),
  ('system:notification:clear',  '清空通知',  'system', 'notification', 'clear',         'POST'),
  ('system:notification:operation','操作列',  'system', 'notification', 'operation',     'GET'),

  -- system 域 - crawler-console
  ('system:crawler-console:manage',  '管理',   'system', 'crawler-console', 'manage',    'POST'),
  ('system:crawler-console:edit',    '编辑',   'system', 'crawler-console', 'edit',      'PUT'),
  ('system:crawler-console:save',    '保存',   'system', 'crawler-console', 'save',      'POST'),
  ('system:crawler-console:sync',    '同步',   'system', 'crawler-console', 'sync',      'POST'),
  ('system:crawler-console:upload',  '上传',   'system', 'crawler-console', 'upload',    'POST'),
  ('system:crawler-console:export',  '导出',   'system', 'crawler-console', 'export',    'POST'),
  ('system:crawler-console:clear',   '清空',   'system', 'crawler-console', 'clear',     'POST'),
  ('system:crawler-console:operation','操作列', 'system', 'crawler-console', 'operation', 'GET'),

  -- system 域 - user-center
  ('system:user-center:edit',         '编辑资料',  'system', 'user-center', 'edit',         'PUT'),
  ('system:user-center:resetPassword','修改密码',  'system', 'user-center', 'resetPassword','POST'),
  ('system:user-center:upload',       '上传头像',  'system', 'user-center', 'upload',       'POST'),

  -- system 域 - login-logs
  ('system:login-logs:export',   '导出日志',  'system', 'login-logs', 'export',            'POST'),
  ('system:login-logs:clear',    '清空日志',  'system', 'login-logs', 'clear',             'POST'),
  ('system:login-logs:operation','操作列',    'system', 'login-logs', 'operation',         'GET'),

  -- data 域
  ('data:dict:add',            '新增字典',     'data', 'dict', 'add',                       'POST'),
  ('data:dict:edit',           '编辑字典',     'data', 'dict', 'edit',                      'PUT'),
  ('data:dict:delete',         '删除字典',     'data', 'dict', 'delete',                    'DELETE'),
  ('data:dict:batchDelete',    '批量删除字典', 'data', 'dict', 'batchDelete',               'POST'),
  ('data:dict:operation',      '操作列',       'data', 'dict', 'operation',                 'GET'),
  ('data:basedata:addTab',     '新增 Tab',     'data', 'basedata', 'addTab',                'POST'),
  ('data:basedata:manage',     '管理 Tab',     'data', 'basedata', 'manage',                'POST'),
  ('data:basedata:editTab',    '编辑 Tab',     'data', 'basedata', 'editTab',               'PUT'),
  ('data:basedata:deleteTab',  '删除 Tab',     'data', 'basedata', 'deleteTab',             'DELETE'),
  ('data:basedata:add',        '新增数据',     'data', 'basedata', 'add',                   'POST'),
  ('data:basedata:edit',       '编辑数据',     'data', 'basedata', 'edit',                  'PUT'),
  ('data:basedata:delete',     '删除数据',     'data', 'basedata', 'delete',                'DELETE'),
  ('data:basedata:export',     '导出数据',     'data', 'basedata', 'export',                'POST'),
  ('data:basedata:operation',  '操作列',       'data', 'basedata', 'operation',             'GET'),
  ('data:attachment:upload',   '上传附件',     'data', 'attachment', 'upload',              'POST'),
  ('data:attachment:delete',   '删除附件',     'data', 'attachment', 'delete',              'DELETE'),
  ('data:attachment:operation','操作列',       'data', 'attachment', 'operation',           'GET'),
  ('data:sql-console:execute', '执行 SQL',     'data', 'sql-console', 'execute',            'POST'),
  ('data:sql-console:save',    '保存',         'data', 'sql-console', 'save',               'POST'),
  ('data:sql-console:export',  '导出结果',     'data', 'sql-console', 'export',             'POST'),
  ('data:sql-console:clear',   '清空',         'data', 'sql-console', 'clear',              'POST'),

  -- monitor 域
  ('monitor:ip:add',            '新增 IP',     'monitor', 'ip', 'add',                       'POST'),
  ('monitor:ip:edit',           '编辑 IP',     'monitor', 'ip', 'edit',                      'PUT'),
  ('monitor:ip:delete',         '删除 IP',     'monitor', 'ip', 'delete',                    'DELETE'),
  ('monitor:ip:batchDelete',    '批量删除 IP', 'monitor', 'ip', 'batchDelete',               'POST'),
  ('monitor:ip:operation',      '操作列',      'monitor', 'ip', 'operation',                 'GET'),
  ('monitor:logs:export',       '导出日志',    'monitor', 'logs', 'export',                   'POST'),
  ('monitor:logs:clear',        '清空日志',    'monitor', 'logs', 'clear',                    'POST'),
  ('monitor:logs:operation',    '操作列',      'monitor', 'logs', 'operation',                'GET'),
  ('monitor:online-users:forceLogout','强制下线','monitor', 'online-users', 'forceLogout',   'POST'),
  ('monitor:online-users:export',  '导出',     'monitor', 'online-users', 'export',          'POST'),
  ('monitor:online-users:operation','操作列',  'monitor', 'online-users', 'operation',       'GET'),
  ('monitor:operation-logs:export',  '导出日志','monitor', 'operation-logs', 'export',       'POST'),
  ('monitor:operation-logs:clear',   '清空日志','monitor', 'operation-logs', 'clear',        'POST'),
  ('monitor:operation-logs:operation','操作列','monitor', 'operation-logs', 'operation',    'GET'),
  ('monitor:system-logs:export',     '导出日志','monitor', 'system-logs', 'export',          'POST'),
  ('monitor:system-logs:clear',      '清空日志','monitor', 'system-logs', 'clear',           'POST'),
  ('monitor:system-logs:operation',  '操作列', 'monitor', 'system-logs', 'operation',       'GET'),
  ('monitor:server-monitor:refresh', '刷新',   'monitor', 'server-monitor', 'refresh',      'POST'),
  ('monitor:server-monitor:export',  '导出',   'monitor', 'server-monitor', 'export',       'POST'),

  -- market-analysis / market-data
  ('market-data:add',           '新增',         'market-data', 'market-data', 'add',      'POST'),
  ('market-data:manage',        '管理',         'market-data', 'market-data', 'manage',   'POST'),
  ('market-data:edit',          '编辑',         'market-data', 'market-data', 'edit',     'PUT'),
  ('market-data:delete',        '删除',         'market-data', 'market-data', 'delete',   'DELETE'),
  ('market-data:export',        '导出数据',     'market-data', 'market-data', 'export',   'POST'),
  ('market-data:operation',     '操作列',       'market-data', 'market-data', 'operation','GET'),
  ('market-analysis:beef-articles:add',   '新增文章','market-analysis', 'beef-articles', 'add',     'POST'),
  ('market-analysis:beef-articles:edit',  '编辑文章','market-analysis', 'beef-articles', 'edit',    'PUT'),
  ('market-analysis:beef-articles:delete','删除文章','market-analysis', 'beef-articles', 'delete', 'DELETE'),
  ('market-analysis:beef-articles:export','导出',   'market-analysis', 'beef-articles', 'export', 'POST'),
  ('market-analysis:charts:export',  '导出图表','market-analysis', 'charts', 'export',            'POST'),
  ('market-analysis:charts:refresh', '刷新',  'market-analysis', 'charts', 'refresh',            'POST'),
  ('market-analysis:overview:refresh','刷新',  'market-analysis', 'overview', 'refresh',          'POST'),
  ('market-analysis:overview:export', '导出',  'market-analysis', 'overview', 'export',           'POST'),

  -- business-analysis
  ('business-analysis:profit-analysis:add',    '新增',  'business-analysis', 'profit-analysis', 'add',     'POST'),
  ('business-analysis:profit-analysis:edit',   '编辑',  'business-analysis', 'profit-analysis', 'edit',    'PUT'),
  ('business-analysis:profit-analysis:delete', '删除',  'business-analysis', 'profit-analysis', 'delete',  'DELETE'),
  ('business-analysis:profit-analysis:export', '导出',  'business-analysis', 'profit-analysis', 'export',  'POST'),
  ('business-analysis:profit-analysis:manage', '管理',  'business-analysis', 'profit-analysis', 'manage',  'POST'),
  ('business-analysis:profit-analysis:save',   '保存',  'business-analysis', 'profit-analysis', 'save',    'POST'),
  ('business-analysis:break-even-analysis:calculate','计算','business-analysis','break-even-analysis','calculate','POST'),
  ('business-analysis:break-even-analysis:export',   '导出','business-analysis','break-even-analysis','export',  'POST'),
  ('business-analysis:break-even-analysis:refresh',  '刷新','business-analysis','break-even-analysis','refresh', 'POST'),

  -- customer-analysis
  ('customer-analysis:basic-info:add',     '新增',  'customer-analysis', 'basic-info', 'add',         'POST'),
  ('customer-analysis:basic-info:edit',    '编辑',  'customer-analysis', 'basic-info', 'edit',        'PUT'),
  ('customer-analysis:basic-info:delete',  '删除',  'customer-analysis', 'basic-info', 'delete',      'DELETE'),
  ('customer-analysis:basic-info:export',  '导出',  'customer-analysis', 'basic-info', 'export',      'POST'),
  ('customer-analysis:business-analysis:analyze','分析','customer-analysis','business-analysis','analyze','POST'),
  ('customer-analysis:business-analysis:export', '导出','customer-analysis','business-analysis','export',  'POST'),
  ('customer-analysis:business-analysis:refresh','刷新','customer-analysis','business-analysis','refresh', 'POST'),
  ('customer-analysis:risk-management:add',    '新增规则','customer-analysis','risk-management','add',   'POST'),
  ('customer-analysis:risk-management:edit',   '编辑规则','customer-analysis','risk-management','edit',  'PUT'),
  ('customer-analysis:risk-management:delete', '删除规则','customer-analysis','risk-management','delete','DELETE'),
  ('customer-analysis:risk-management:export', '导出',  'customer-analysis','risk-management','export',   'POST'),

  -- inventory-analysis
  ('inventory-analysis:scale:refresh',      '刷新',  'inventory-analysis', 'scale',      'refresh', 'POST'),
  ('inventory-analysis:scale:export',       '导出',  'inventory-analysis', 'scale',      'export',  'POST'),
  ('inventory-analysis:structure:refresh',  '刷新',  'inventory-analysis', 'structure',  'refresh', 'POST'),
  ('inventory-analysis:structure:export',   '导出',  'inventory-analysis', 'structure',  'export',  'POST'),
  ('inventory-analysis:location:refresh',  '刷新',  'inventory-analysis', 'location',  'refresh', 'POST'),
  ('inventory-analysis:location:export',    '导出',  'inventory-analysis', 'location',  'export',  'POST'),

  -- quant-analysis
  ('quant-analysis:strategy:add',         '新建策略',  'quant-analysis', 'strategy', 'add',         'POST'),
  ('quant-analysis:strategy:edit',        '编辑策略',  'quant-analysis', 'strategy', 'edit',        'PUT'),
  ('quant-analysis:strategy:delete',      '删除策略',  'quant-analysis', 'strategy', 'delete',      'DELETE'),
  ('quant-analysis:strategy:save',        '保存策略',  'quant-analysis', 'strategy', 'save',        'POST'),
  ('quant-analysis:strategy:version',     '历史版本',  'quant-analysis', 'strategy', 'version',     'POST'),
  ('quant-analysis:strategy:backtest',    '进入回测',  'quant-analysis', 'strategy', 'backtest',    'POST'),
  ('quant-analysis:strategy:export',      '导出',      'quant-analysis', 'strategy', 'export',      'POST'),
  ('quant-analysis:backtest-hub:run',     '运行回测',  'quant-analysis', 'backtest-hub', 'run',     'POST'),
  ('quant-analysis:backtest-hub:stop',    '停止回测',  'quant-analysis', 'backtest-hub', 'stop',    'POST'),
  ('quant-analysis:backtest-hub:history', '查看历史',  'quant-analysis', 'backtest-hub', 'history', 'POST'),
  ('quant-analysis:backtest-hub:compare', '对比分析',  'quant-analysis', 'backtest-hub', 'compare', 'POST'),
  ('quant-analysis:backtest-hub:export',  '导出报告',  'quant-analysis', 'backtest-hub', 'export',  'POST'),
  ('quant-analysis:backtest-hub:optimization','参数优化','quant-analysis','backtest-hub','optimization','POST'),
  ('quant-analysis:factor:add',           '新建因子',  'quant-analysis', 'factor', 'add',           'POST'),
  ('quant-analysis:factor:edit',          '编辑因子',  'quant-analysis', 'factor', 'edit',          'PUT'),
  ('quant-analysis:factor:delete',        '删除因子',  'quant-analysis', 'factor', 'delete',        'DELETE'),
  ('quant-analysis:factor:export',        '导出',      'quant-analysis', 'factor', 'export',        'POST'),
  ('quant-analysis:paper-trade:add',      '新建账户',  'quant-analysis', 'paper-trade', 'add',      'POST'),
  ('quant-analysis:paper-trade:edit',     '编辑账户',  'quant-analysis', 'paper-trade', 'edit',     'PUT'),
  ('quant-analysis:paper-trade:delete',   '删除账户',  'quant-analysis', 'paper-trade', 'delete',   'DELETE'),
  ('quant-analysis:paper-trade:trade',    '下单交易',  'quant-analysis', 'paper-trade', 'trade',    'POST'),
  ('quant-analysis:paper-trade:cancel',   '撤单',      'quant-analysis', 'paper-trade', 'cancel',   'POST'),
  ('quant-analysis:gateway:add',          '连接通道',  'quant-analysis', 'gateway', 'add',          'POST'),
  ('quant-analysis:gateway:delete',       '断开通道',  'quant-analysis', 'gateway', 'delete',       'DELETE'),
  ('quant-analysis:gateway:trade',        '提交委托',  'quant-analysis', 'gateway', 'trade',        'POST'),
  ('quant-analysis:gateway:manage',       '配置告警',  'quant-analysis', 'gateway', 'manage',       'POST'),
  ('quant-analysis:gateway:refresh',      '刷新',      'quant-analysis', 'gateway', 'refresh',      'POST'),
  ('quant-analysis:monitor:add',          '新增监控',  'quant-analysis', 'monitor', 'add',          'POST'),
  ('quant-analysis:monitor:edit',         '编辑监控',  'quant-analysis', 'monitor', 'edit',         'PUT'),
  ('quant-analysis:monitor:delete',       '删除监控',  'quant-analysis', 'monitor', 'delete',       'DELETE'),
  ('quant-analysis:monitor:export',       '导出',      'quant-analysis', 'monitor', 'export',       'POST')
ON CONFLICT (code) DO UPDATE SET
  name     = EXCLUDED.name,
  domain   = EXCLUDED.domain,
  resource = EXCLUDED.resource,
  action   = EXCLUDED.action,
  method   = EXCLUDED.method;

-- ─── 4. 默认角色→按钮权限（兜底） ────────────────────────────────────────────
-- 给 R_SUPER / R_ADMIN 角色分配全量按钮权限，保证向后兼容
INSERT INTO sys_role_button_permissions (role_id, button_key)
SELECT r.id, p.code
FROM roles r
CROSS JOIN iam_permissions p
WHERE r.role_code IN ('R_SUPER', 'R_ADMIN', 'r_super', 'super_admin', 'service_role')
ON CONFLICT (role_id, button_key) DO NOTHING;

-- =============================================================================
-- T1.x 阶段（2026-07-09）— 用户级权限快照 + 双向 trigger
-- =============================================================================
-- 设计纠正（基于事实审计）：
--   任务原文："app_users.roles ↔ sys_role_button_permissions 双向同步"
--   事实：app_users 只有 role_id（单数，关联 roles.id），没有 roles 数组字段
--   （见 src/api/system/system-manage-users.ts:259 与 docs/PERMISSIONS.md §2.3）
--   决策：新增中间表 sys_user_button_permissions(user_id, button_key) 作为"用户级权限快照"，
--   供查询优化使用。源真值仍是 roles → role_id → sys_role_button_permissions。
-- ---------------------------------------------------------------------

-- ─── 4.1 用户级权限快照表 ────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS sys_user_button_permissions (
    id         BIGSERIAL PRIMARY KEY,
    user_id    UUID NOT NULL REFERENCES app_users(id) ON DELETE CASCADE,
    button_key TEXT NOT NULL,
    source     TEXT NOT NULL DEFAULT 'role_inherit',
    -- 'role_inherit' = 通过 role_id 自动继承
    -- 'manual'       = 管理员手工分配（覆盖继承）
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(user_id, button_key)
);
COMMENT ON TABLE sys_user_button_permissions IS '用户级按钮权限快照（缓存层），源真值在 sys_role_button_permissions';

CREATE INDEX IF NOT EXISTS idx_sys_user_btn_perm_user     ON sys_user_button_permissions(user_id);
CREATE INDEX IF NOT EXISTS idx_sys_user_btn_perm_btn_key  ON sys_user_button_permissions(button_key);

DROP TRIGGER IF EXISTS trg_sys_user_btn_perm_updated_at ON sys_user_button_permissions;
CREATE TRIGGER trg_sys_user_btn_perm_updated_at
BEFORE UPDATE ON sys_user_button_permissions
FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ─── 4.2 触发器：当 app_users.role_id 变化时，重算该用户的按钮权限快照 ────────
-- 设计：UPSERT 模式；保留 source='manual' 的手工分配
CREATE OR REPLACE FUNCTION trg_recalc_user_button_perms() RETURNS TRIGGER AS $$
DECLARE
    affected_user_id UUID;
BEGIN
    -- 1) DELETE 非 manual 的旧记录
    affected_user_id := COALESCE(NEW.id, OLD.id);
    DELETE FROM sys_user_button_permissions
    WHERE user_id = affected_user_id
      AND source = 'role_inherit';

    -- 2) INSERT 新角色下的全量按钮（INSERT OR IGNORE 用 ON CONFLICT）
    IF NEW.role_id IS NOT NULL THEN
        INSERT INTO sys_user_button_permissions (user_id, button_key, source)
        SELECT NEW.id, rbp.button_key, 'role_inherit'
        FROM sys_role_button_permissions rbp
        WHERE rbp.role_id = NEW.role_id
        ON CONFLICT (user_id, button_key) DO NOTHING;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS ai_app_users_role_id ON app_users;
CREATE TRIGGER ai_app_users_role_id
AFTER INSERT ON app_users
FOR EACH ROW EXECUTE FUNCTION trg_recalc_user_button_perms();

DROP TRIGGER IF EXISTS au_app_users_role_id ON app_users;
CREATE TRIGGER au_app_users_role_id
AFTER UPDATE OF role_id ON app_users
FOR EACH ROW
WHEN (OLD.role_id IS DISTINCT FROM NEW.role_id)
EXECUTE FUNCTION trg_recalc_user_button_perms();

-- ─── 4.3 触发器：当 sys_role_button_permissions 变化时，全量刷新该角色下所有用户的快照 ──
CREATE OR REPLACE FUNCTION trg_recalc_role_users_button_perms() RETURNS TRIGGER AS $$
DECLARE
    affected_role_id UUID;
BEGIN
    -- 取得 role_id（NEW 或 OLD）
    affected_role_id := COALESCE(NEW.role_id, OLD.role_id);
    IF affected_role_id IS NULL THEN
        RETURN COALESCE(NEW, OLD);
    END IF;

    -- 1) 删除该角色下所有 user 的 role_inherit 记录
    DELETE FROM sys_user_button_permissions
    WHERE user_id IN (SELECT id FROM app_users WHERE role_id = affected_role_id)
      AND source = 'role_inherit';

    -- 2) 重新插入该角色的全量按钮
    INSERT INTO sys_user_button_permissions (user_id, button_key, source)
    SELECT au.id, rbp.button_key, 'role_inherit'
    FROM app_users au
    JOIN sys_role_button_permissions rbp ON rbp.role_id = au.role_id
    WHERE au.role_id = affected_role_id
    ON CONFLICT (user_id, button_key) DO NOTHING;

    RETURN COALESCE(NEW, OLD);
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS ai_sys_role_button_permissions ON sys_role_button_permissions;
CREATE TRIGGER ai_sys_role_button_permissions
AFTER INSERT ON sys_role_button_permissions
FOR EACH ROW EXECUTE FUNCTION trg_recalc_role_users_button_perms();

DROP TRIGGER IF EXISTS ad_sys_role_button_permissions ON sys_role_button_permissions;
CREATE TRIGGER ad_sys_role_button_permissions
AFTER DELETE ON sys_role_button_permissions
FOR EACH ROW EXECUTE FUNCTION trg_recalc_role_users_button_perms();

DROP TRIGGER IF EXISTS au_sys_role_button_permissions ON sys_role_button_permissions;
CREATE TRIGGER au_sys_role_button_permissions
AFTER UPDATE ON sys_role_button_permissions
FOR EACH ROW EXECUTE FUNCTION trg_recalc_role_users_button_perms();

-- ─── 4.4 默认 R_SUPER 用户级兜底（确保任何 SUP 用户立即拥有全量按钮） ─────
INSERT INTO sys_user_button_permissions (user_id, button_key, source)
SELECT au.id, p.code, 'role_inherit'
FROM app_users au
JOIN roles r ON r.id = au.role_id
CROSS JOIN iam_permissions p
WHERE r.role_code IN ('R_SUPER', 'R_ADMIN', 'r_super', 'super_admin', 'service_role')
ON CONFLICT (user_id, button_key) DO NOTHING;

-- =============================================================================
-- T1.x 阶段追加段（2026-07-09）— 148 个装饰器导出的 perm_key
-- =============================================================================
-- 数据源：scripts/sync_perm_registry.py --write-sql
-- 涵盖 18 个业务域：article / backtest / business / code_generator / crawler /
--                  crm / datacenter / futures_discount / iam / inventory /
--                  llm_settings / macro_analysis / market_data / monitor /
--                  ollama / scheduler / strategies / trading
-- 幂等：ON CONFLICT (code) DO UPDATE
-- ---------------------------------------------------------------------

INSERT INTO iam_permissions (code, name, domain, resource, action, method) VALUES
  ('article:article:add', 'article', 'article', 'article', 'add', 'POST'),
  ('article:article:archive', 'article', 'article', 'article', 'archive', 'POST'),
  ('article:article:delete', 'article', 'article', 'article', 'delete', 'POST'),
  ('article:article:edit', 'article', 'article', 'article', 'edit', 'POST'),
  ('article:article:publish', 'article', 'article', 'article', 'publish', 'POST'),
  ('article:category:add', 'category', 'article', 'category', 'add', 'POST'),
  ('article:category:delete', 'category', 'article', 'category', 'delete', 'POST'),
  ('article:category:disable', 'category', 'article', 'category', 'disable', 'POST'),
  ('article:category:edit', 'category', 'article', 'category', 'edit', 'POST'),
  ('article:category:enable', 'category', 'article', 'category', 'enable', 'POST'),
  ('backtest:backtest:add', 'backtest', 'backtest', 'backtest', 'add', 'POST'),
  ('backtest:backtest:cancel', 'backtest', 'backtest', 'backtest', 'cancel', 'POST'),
  ('backtest:backtest:delete', 'backtest', 'backtest', 'backtest', 'delete', 'POST'),
  ('backtest:backtest:run', 'backtest', 'backtest', 'backtest', 'run', 'POST'),
  ('business:business:add', 'business', 'business', 'business', 'add', 'POST'),
  ('business:business:delete', 'business', 'business', 'business', 'delete', 'POST'),
  ('business:business:edit', 'business', 'business', 'business', 'edit', 'POST'),
  ('business:draft:delete', 'draft', 'business', 'draft', 'delete', 'POST'),
  ('business:draft:save', 'draft', 'business', 'draft', 'save', 'POST'),
  ('code_generator:api:add', 'api', 'code_generator', 'api', 'add', 'POST'),
  ('code_generator:api:build', 'api', 'code_generator', 'api', 'build', 'POST'),
  ('code_generator:api:delete', 'api', 'code_generator', 'api', 'delete', 'POST'),
  ('code_generator:api:executeDDL', 'api', 'code_generator', 'api', 'executeDDL', 'POST'),
  ('code_generator:api:preview', 'api', 'code_generator', 'api', 'preview', 'POST'),
  ('code_generator:api:save', 'api', 'code_generator', 'api', 'save', 'POST'),
  ('code_generator:api:syncFields', 'api', 'code_generator', 'api', 'syncFields', 'POST'),
  ('crawler:api:add', 'api', 'crawler', 'api', 'add', 'POST'),
  ('crawler:api:batchDelete', 'api', 'crawler', 'api', 'batchDelete', 'POST'),
  ('crawler:api:capture', 'api', 'crawler', 'api', 'capture', 'POST'),
  ('crawler:api:clearLogs', 'api', 'crawler', 'api', 'clearLogs', 'POST'),
  ('crawler:api:delete', 'api', 'crawler', 'api', 'delete', 'POST'),
  ('crawler:api:disable', 'api', 'crawler', 'api', 'disable', 'POST'),
  ('crawler:api:edit', 'api', 'crawler', 'api', 'edit', 'POST'),
  ('crawler:api:enable', 'api', 'crawler', 'api', 'enable', 'POST'),
  ('crawler:api:loginVerify', 'api', 'crawler', 'api', 'loginVerify', 'POST'),
  ('crawler:api:openBrowser', 'api', 'crawler', 'api', 'openBrowser', 'POST'),
  ('crawler:api:scanLogin', 'api', 'crawler', 'api', 'scanLogin', 'POST'),
  ('crawler:api:start', 'api', 'crawler', 'api', 'start', 'POST'),
  ('crawler:api:startCattleGlobal', 'api', 'crawler', 'api', 'startCattleGlobal', 'POST'),
  ('crawler:api:stop', 'api', 'crawler', 'api', 'stop', 'POST'),
  ('crawler:api:stopCattleGlobal', 'api', 'crawler', 'api', 'stopCattleGlobal', 'POST'),
  ('crawler:api:sync', 'api', 'crawler', 'api', 'sync', 'POST'),
  ('crawler:api:updateConfig', 'api', 'crawler', 'api', 'updateConfig', 'POST'),
  ('crawler:api:upload', 'api', 'crawler', 'api', 'upload', 'POST'),
  ('crm:contact:add', 'contact', 'crm', 'contact', 'add', 'POST'),
  ('crm:contact:delete', 'contact', 'crm', 'contact', 'delete', 'POST'),
  ('crm:contact:edit', 'contact', 'crm', 'contact', 'edit', 'POST'),
  ('crm:contact:setPrimary', 'contact', 'crm', 'contact', 'setPrimary', 'POST'),
  ('datacenter:api:add', 'api', 'datacenter', 'api', 'add', 'POST'),
  ('datacenter:api:delete', 'api', 'datacenter', 'api', 'delete', 'POST'),
  ('datacenter:api:edit', 'api', 'datacenter', 'api', 'edit', 'POST'),
  ('futures_discount:api:calculate', 'api', 'futures_discount', 'api', 'calculate', 'POST'),
  ('iam:api:login', 'api', 'iam', 'api', 'login', 'POST'),
  ('iam:auth:refreshPerms', 'auth', 'iam', 'auth', 'refreshPerms', 'POST'),
  ('iam:field-perm:add', 'field-perm', 'iam', 'field-perm', 'add', 'POST'),
  ('iam:field-perm:batchSave', 'field-perm', 'iam', 'field-perm', 'batchSave', 'POST'),
  ('iam:field-perm:delete', 'field-perm', 'iam', 'field-perm', 'delete', 'POST'),
  ('iam:field-perm:edit', 'field-perm', 'iam', 'field-perm', 'edit', 'POST'),
  ('iam:permission:add', 'permission', 'iam', 'permission', 'add', 'POST'),
  ('iam:permission:delete', 'permission', 'iam', 'permission', 'delete', 'POST'),
  ('iam:permission:edit', 'permission', 'iam', 'permission', 'edit', 'POST'),
  ('iam:role:add', 'role', 'iam', 'role', 'add', 'POST'),
  ('iam:role:assignPermissionToRole', 'role', 'iam', 'role', 'assignPermissionToRole', 'POST'),
  ('iam:role:delete', 'role', 'iam', 'role', 'delete', 'POST'),
  ('iam:role:edit', 'role', 'iam', 'role', 'edit', 'POST'),
  ('iam:user:add', 'user', 'iam', 'user', 'add', 'POST'),
  ('iam:user:assignRole', 'user', 'iam', 'user', 'assignRole', 'POST'),
  ('iam:user:delete', 'user', 'iam', 'user', 'delete', 'POST'),
  ('iam:user:edit', 'user', 'iam', 'user', 'edit', 'POST'),
  ('inventory:warehouse:add', 'warehouse', 'inventory', 'warehouse', 'add', 'POST'),
  ('inventory:warehouse:delete', 'warehouse', 'inventory', 'warehouse', 'delete', 'POST'),
  ('inventory:warehouse:edit', 'warehouse', 'inventory', 'warehouse', 'edit', 'POST'),
  ('llm_settings:api:add', 'api', 'llm_settings', 'api', 'add', 'POST'),
  ('llm_settings:api:delete', 'api', 'llm_settings', 'api', 'delete', 'POST'),
  ('llm_settings:api:edit', 'api', 'llm_settings', 'api', 'edit', 'POST'),
  ('macro_analysis:api:run', 'api', 'macro_analysis', 'api', 'run', 'POST'),
  ('market_data:api:add', 'api', 'market_data', 'api', 'add', 'POST'),
  ('market_data:api:delete', 'api', 'market_data', 'api', 'delete', 'POST'),
  ('market_data:api:edit', 'api', 'market_data', 'api', 'edit', 'POST'),
  ('market_data:api:export', 'api', 'market_data', 'api', 'export', 'POST'),
  ('market_data:api:trigger', 'api', 'market_data', 'api', 'trigger', 'POST'),
  ('monitor:server:add', 'server', 'monitor', 'server', 'add', 'POST'),
  ('monitor:server:delete', 'server', 'monitor', 'server', 'delete', 'POST'),
  ('monitor:server:edit', 'server', 'monitor', 'server', 'edit', 'POST'),
  ('ollama:api:chat', 'api', 'ollama', 'api', 'chat', 'POST'),
  ('ollama:api:openai', 'api', 'ollama', 'api', 'openai', 'POST'),
  ('ollama:api:preload', 'api', 'ollama', 'api', 'preload', 'POST'),
  ('ollama:api:unload', 'api', 'ollama', 'api', 'unload', 'POST'),
  ('scheduler:api:add', 'api', 'scheduler', 'api', 'add', 'POST'),
  ('scheduler:api:delete', 'api', 'scheduler', 'api', 'delete', 'POST'),
  ('scheduler:api:edit', 'api', 'scheduler', 'api', 'edit', 'POST'),
  ('scheduler:api:pause', 'api', 'scheduler', 'api', 'pause', 'POST'),
  ('scheduler:api:resume', 'api', 'scheduler', 'api', 'resume', 'POST'),
  ('scheduler:api:run', 'api', 'scheduler', 'api', 'run', 'POST'),
  ('scheduler:api:start', 'api', 'scheduler', 'api', 'start', 'POST'),
  ('scheduler:api:stop', 'api', 'scheduler', 'api', 'stop', 'POST'),
  ('strategies:strategy:activate', 'strategy', 'strategies', 'strategy', 'activate', 'POST'),
  ('strategies:strategy:add', 'strategy', 'strategies', 'strategy', 'add', 'POST'),
  ('strategies:strategy:delete', 'strategy', 'strategies', 'strategy', 'delete', 'POST'),
  ('strategies:strategy:edit', 'strategy', 'strategies', 'strategy', 'edit', 'POST'),
  ('strategies:strategy:pause', 'strategy', 'strategies', 'strategy', 'pause', 'POST'),
  ('strategies:strategy:promote', 'strategy', 'strategies', 'strategy', 'promote', 'POST'),
  ('trading:order:add', 'order', 'trading', 'order', 'add', 'POST')
ON CONFLICT (code) DO UPDATE SET
  name     = EXCLUDED.name,
  domain   = EXCLUDED.domain,
  resource = EXCLUDED.resource,
  action   = EXCLUDED.action,
  method   = EXCLUDED.method;

-- 同步：刷新全量角色的兜底（之前已分配的不变）
INSERT INTO sys_role_button_permissions (role_id, button_key)
SELECT r.id, p.code
FROM roles r
CROSS JOIN iam_permissions p
WHERE r.role_code IN ('R_SUPER', 'R_ADMIN', 'r_super', 'super_admin', 'service_role')
ON CONFLICT (role_id, button_key) DO NOTHING;

COMMIT;

-- =============================================================================
-- 验证查询
-- =============================================================================
-- SELECT COUNT(*) AS perm_count FROM iam_permissions;
-- SELECT role_code, COUNT(*) AS btn_count
--   FROM sys_role_button_permissions rbp
--   JOIN roles r ON r.id = rbp.role_id
--  WHERE r.role_code = 'R_SUPER'
--  GROUP BY role_code;
-- =============================================================================
-- sync_perm_registry.py 生成的 SQL
-- 幂等：重复执行安全

INSERT INTO iam_permissions (code, name, domain, resource, action, method) VALUES
  ('article:article:add', 'article', 'article', 'article', 'add', 'POST'),
  ('article:article:archive', 'article', 'article', 'article', 'archive', 'POST'),
  ('article:article:delete', 'article', 'article', 'article', 'delete', 'POST'),
  ('article:article:edit', 'article', 'article', 'article', 'edit', 'POST'),
  ('article:article:publish', 'article', 'article', 'article', 'publish', 'POST'),
  ('article:category:add', 'category', 'article', 'category', 'add', 'POST'),
  ('article:category:delete', 'category', 'article', 'category', 'delete', 'POST'),
  ('article:category:disable', 'category', 'article', 'category', 'disable', 'POST'),
  ('article:category:edit', 'category', 'article', 'category', 'edit', 'POST'),
  ('article:category:enable', 'category', 'article', 'category', 'enable', 'POST'),
  ('backtest:backtest:add', 'backtest', 'backtest', 'backtest', 'add', 'POST'),
  ('backtest:backtest:cancel', 'backtest', 'backtest', 'backtest', 'cancel', 'POST'),
  ('backtest:backtest:delete', 'backtest', 'backtest', 'backtest', 'delete', 'POST'),
  ('backtest:backtest:run', 'backtest', 'backtest', 'backtest', 'run', 'POST'),
  ('business:business:add', 'business', 'business', 'business', 'add', 'POST'),
  ('business:business:delete', 'business', 'business', 'business', 'delete', 'POST'),
  ('business:business:edit', 'business', 'business', 'business', 'edit', 'POST'),
  ('business:draft:delete', 'draft', 'business', 'draft', 'delete', 'POST'),
  ('business:draft:save', 'draft', 'business', 'draft', 'save', 'POST'),
  ('code_generator:api:add', 'api', 'code_generator', 'api', 'add', 'POST'),
  ('code_generator:api:build', 'api', 'code_generator', 'api', 'build', 'POST'),
  ('code_generator:api:delete', 'api', 'code_generator', 'api', 'delete', 'POST'),
  ('code_generator:api:executeDDL', 'api', 'code_generator', 'api', 'executeDDL', 'POST'),
  ('code_generator:api:preview', 'api', 'code_generator', 'api', 'preview', 'POST'),
  ('code_generator:api:save', 'api', 'code_generator', 'api', 'save', 'POST'),
  ('code_generator:api:syncFields', 'api', 'code_generator', 'api', 'syncFields', 'POST'),
  ('crawler:api:add', 'api', 'crawler', 'api', 'add', 'POST'),
  ('crawler:api:batchDelete', 'api', 'crawler', 'api', 'batchDelete', 'POST'),
  ('crawler:api:capture', 'api', 'crawler', 'api', 'capture', 'POST'),
  ('crawler:api:delete', 'api', 'crawler', 'api', 'delete', 'POST'),
  ('crawler:api:disable', 'api', 'crawler', 'api', 'disable', 'POST'),
  ('crawler:api:edit', 'api', 'crawler', 'api', 'edit', 'POST'),
  ('crawler:api:enable', 'api', 'crawler', 'api', 'enable', 'POST'),
  ('crawler:api:import', 'api', 'crawler', 'api', 'import', 'POST'),
  ('crawler:api:login', 'api', 'crawler', 'api', 'login', 'POST'),
  ('crawler:api:manual', 'api', 'crawler', 'api', 'manual', 'POST'),
  ('crawler:api:openBrowser', 'api', 'crawler', 'api', 'openBrowser', 'POST'),
  ('crawler:api:qrcode', 'api', 'crawler', 'api', 'qrcode', 'POST'),
  ('crawler:api:request', 'api', 'crawler', 'api', 'request', 'POST'),
  ('crawler:api:start', 'api', 'crawler', 'api', 'start', 'POST'),
  ('crawler:api:stop', 'api', 'crawler', 'api', 'stop', 'POST'),
  ('crm:api:add', 'api', 'crm', 'api', 'add', 'POST'),
  ('crm:api:delete', 'api', 'crm', 'api', 'delete', 'POST'),
  ('crm:api:disable', 'api', 'crm', 'api', 'disable', 'POST'),
  ('crm:api:edit', 'api', 'crm', 'api', 'edit', 'POST'),
  ('crm:api:enable', 'api', 'crm', 'api', 'enable', 'POST'),
  ('datacenter:api:activate', 'api', 'datacenter', 'api', 'activate', 'POST'),
  ('datacenter:api:add', 'api', 'datacenter', 'api', 'add', 'POST'),
  ('datacenter:api:complete', 'api', 'datacenter', 'api', 'complete', 'POST'),
  ('datacenter:api:deactivate', 'api', 'datacenter', 'api', 'deactivate', 'POST'),
  ('datacenter:api:delete', 'api', 'datacenter', 'api', 'delete', 'POST'),
  ('datacenter:api:edit', 'api', 'datacenter', 'api', 'edit', 'POST'),
  ('datacenter:api:fail', 'api', 'datacenter', 'api', 'fail', 'POST'),
  ('datacenter:api:start', 'api', 'datacenter', 'api', 'start', 'POST'),
  ('futures_discount:api:calculate', 'api', 'futures_discount', 'api', 'calculate', 'POST'),
  ('iam:api:login', 'api', 'iam', 'api', 'login', 'POST'),
  ('iam:auth:refreshPerms', 'auth', 'iam', 'auth', 'refreshPerms', 'POST'),
  ('iam:field-perm:add', 'field-perm', 'iam', 'field-perm', 'add', 'POST'),
  ('iam:field-perm:batchSave', 'field-perm', 'iam', 'field-perm', 'batchSave', 'POST'),
  ('iam:field-perm:delete', 'field-perm', 'iam', 'field-perm', 'delete', 'POST'),
  ('iam:field-perm:edit', 'field-perm', 'iam', 'field-perm', 'edit', 'POST'),
  ('iam:permission:add', 'permission', 'iam', 'permission', 'add', 'POST'),
  ('iam:permission:delete', 'permission', 'iam', 'permission', 'delete', 'POST'),
  ('iam:permission:edit', 'permission', 'iam', 'permission', 'edit', 'POST'),
  ('iam:role:add', 'role', 'iam', 'role', 'add', 'POST'),
  ('iam:role:assignPermissionToRole', 'role', 'iam', 'role', 'assignPermissionToRole', 'POST'),
  ('iam:role:delete', 'role', 'iam', 'role', 'delete', 'POST'),
  ('iam:role:edit', 'role', 'iam', 'role', 'edit', 'POST'),
  ('iam:user:add', 'user', 'iam', 'user', 'add', 'POST'),
  ('iam:user:assignRole', 'user', 'iam', 'user', 'assignRole', 'POST'),
  ('iam:user:delete', 'user', 'iam', 'user', 'delete', 'POST'),
  ('iam:user:edit', 'user', 'iam', 'user', 'edit', 'POST'),
  ('inventory:api:add', 'api', 'inventory', 'api', 'add', 'POST'),
  ('inventory:api:delete', 'api', 'inventory', 'api', 'delete', 'POST'),
  ('inventory:api:edit', 'api', 'inventory', 'api', 'edit', 'POST'),
  ('llm_settings:api:add', 'api', 'llm_settings', 'api', 'add', 'POST'),
  ('llm_settings:api:delete', 'api', 'llm_settings', 'api', 'delete', 'POST'),
  ('llm_settings:api:edit', 'api', 'llm_settings', 'api', 'edit', 'POST'),
  ('llm_settings:api:test', 'api', 'llm_settings', 'api', 'test', 'POST'),
  ('llm_settings:api:unified', 'api', 'llm_settings', 'api', 'unified', 'POST'),
  ('macro_analysis:api:save', 'api', 'macro_analysis', 'api', 'save', 'POST'),
  ('macro_analysis:api:upload', 'api', 'macro_analysis', 'api', 'upload', 'POST'),
  ('market_data:api:add', 'api', 'market_data', 'api', 'add', 'POST'),
  ('monitor:api:add', 'api', 'monitor', 'api', 'add', 'POST'),
  ('monitor:api:record', 'api', 'monitor', 'api', 'record', 'POST'),
  ('ollama:api:chat', 'api', 'ollama', 'api', 'chat', 'POST'),
  ('ollama:api:openai', 'api', 'ollama', 'api', 'openai', 'POST'),
  ('ollama:api:preload', 'api', 'ollama', 'api', 'preload', 'POST'),
  ('ollama:api:unload', 'api', 'ollama', 'api', 'unload', 'POST'),
  ('scheduler:api:add', 'api', 'scheduler', 'api', 'add', 'POST'),
  ('scheduler:api:delete', 'api', 'scheduler', 'api', 'delete', 'POST'),
  ('scheduler:api:edit', 'api', 'scheduler', 'api', 'edit', 'POST'),
  ('scheduler:api:pause', 'api', 'scheduler', 'api', 'pause', 'POST'),
  ('scheduler:api:resume', 'api', 'scheduler', 'api', 'resume', 'POST'),
  ('scheduler:api:run', 'api', 'scheduler', 'api', 'run', 'POST'),
  ('scheduler:api:start', 'api', 'scheduler', 'api', 'start', 'POST'),
  ('scheduler:api:stop', 'api', 'scheduler', 'api', 'stop', 'POST'),
  ('strategies:strategy:activate', 'strategy', 'strategies', 'strategy', 'activate', 'POST'),
  ('strategies:strategy:add', 'strategy', 'strategies', 'strategy', 'add', 'POST'),
  ('strategies:strategy:delete', 'strategy', 'strategies', 'strategy', 'delete', 'POST'),
  ('strategies:strategy:edit', 'strategy', 'strategies', 'strategy', 'edit', 'POST'),
  ('strategies:strategy:pause', 'strategy', 'strategies', 'strategy', 'pause', 'POST'),
  ('strategies:strategy:promote', 'strategy', 'strategies', 'strategy', 'promote', 'POST'),
  ('trading:order:add', 'order', 'trading', 'order', 'add', 'POST')

ON CONFLICT (code) DO UPDATE SET
  name = EXCLUDED.name,
  domain = EXCLUDED.domain,
  resource = EXCLUDED.resource,
  action = EXCLUDED.action;
