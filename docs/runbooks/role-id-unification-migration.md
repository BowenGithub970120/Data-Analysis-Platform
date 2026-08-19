# 迁移 Runbook：sys_role.id 与 auth.roles.id 统一

| 字段             | 值                                               |
| ---------------- | ------------------------------------------------ |
| **Runbook ID**   | RB-020                                           |
| **关联 ADR**     | [ADR-020](../ADR/ADR-020-role-id-unification.md) |
| **SEV 等级**     | SEV-3（影响角色管理功能，不影响已有登录会话）    |
| **预计停机时间** | < 10 分钟（数据库事务执行期间）                  |
| **建议执行窗口** | 低峰期（凌晨 2:00–4:00 或周末）                  |
| **回滚时间**     | < 15 分钟                                        |
| **前置依赖**     | Supabase 项目 `cmrenqrorgrgebmbbcjr` 管理权限    |

---

## 0. 前置条件

### 所需权限

- [ ] Supabase Dashboard 管理员权限
- [ ] Supabase SQL Editor 访问权限
- [ ] FastAPI 后端部署权限（如需同步修改后端）

### 受影响组件

| 组件                | 影响                                            | 是否需要停机   |
| ------------------- | ----------------------------------------------- | -------------- |
| Supabase PostgreSQL | DDL + DML 变更                                  | 是（事务锁）   |
| FastAPI 后端        | 角色创建逻辑可能需要调整                        | 否（可热更新） |
| Vue 3 前端          | 无代码变更（ID 对前端透明）                     | 否             |
| PostgREST RPC       | `get_menus_for_current_user` / `set_role_menus` | 否（逻辑不变） |

### 通知清单

- [ ] 团队群通知：迁移窗口 + 预计影响
- [ ] 用户公告（如有）：系统维护通知

---

## 1. 迁移前准备

### 1.1 备份受影响表

```sql
-- 1. 查看当前数据量
SELECT 'auth.roles' AS table_name, count(*) AS row_count FROM auth.roles
UNION ALL
SELECT 'sys_role', count(*) FROM sys_role
UNION ALL
SELECT 'sys_role_menu', count(*) FROM sys_role_menu
UNION ALL
SELECT 'sys_role_user', count(*) FROM sys_role_user
UNION ALL
SELECT 'sys_role_button_permissions', count(*) FROM sys_role_button_permissions;
```

```sql
-- 2. 创建备份表（在 Supabase SQL Editor 中执行）
CREATE TABLE IF NOT EXISTS backup_auth_roles_20260722 AS SELECT * FROM auth.roles;
CREATE TABLE IF NOT EXISTS backup_sys_role_20260722 AS SELECT * FROM sys_role;
CREATE TABLE IF NOT EXISTS backup_sys_role_menu_20260722 AS SELECT * FROM sys_role_menu;
CREATE TABLE IF NOT EXISTS backup_sys_role_user_20260722 AS SELECT * FROM sys_role_user;
CREATE TABLE IF NOT EXISTS backup_sys_role_button_permissions_20260722 AS SELECT * FROM sys_role_button_permissions;

-- 3. 验证备份行数一致
SELECT 'auth.roles' AS tbl, (SELECT count(*) FROM auth.roles) AS original, (SELECT count(*) FROM backup_auth_roles_20260722) AS backup
UNION ALL
SELECT 'sys_role', (SELECT count(*) FROM sys_role), (SELECT count(*) FROM backup_sys_role_20260722)
UNION ALL
SELECT 'sys_role_menu', (SELECT count(*) FROM sys_role_menu), (SELECT count(*) FROM backup_sys_role_menu_20260722)
UNION ALL
SELECT 'sys_role_user', (SELECT count(*) FROM sys_role_user), (SELECT count(*) FROM backup_sys_role_user_20260722)
UNION ALL
SELECT 'sys_role_button_permissions', (SELECT count(*) FROM sys_role_button_permissions), (SELECT count(*) FROM backup_sys_role_button_permissions_20260722);
-- 预期：每行 original = backup
```

### 1.2 诊断当前状态

```sql
-- 查看 auth.roles 和 sys_role 的 ID 对照关系
SELECT
    ar.id AS auth_role_id,
    ar.role_code AS auth_role_code,
    ar.role_name AS auth_role_name,
    sr.id AS sys_role_id,
    sr.role_code AS sys_role_code,
    sr.role_name AS sys_role_name
FROM auth.roles ar
FULL OUTER JOIN sys_role sr ON ar.role_code = sr.role_code
ORDER BY COALESCE(ar.role_code, sr.role_code);
-- 预期：每个 role_code 在两表中都存在，但 id 不同
```

```sql
-- 检查 sys_role 当前所在的 schema
SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_name IN ('sys_role', 'sys_role_menu', 'sys_role_user', 'sys_role_button_permissions');
-- 记录当前 schema 名称（可能不是 public）
```

```sql
-- 检查外键关系
SELECT
    tc.table_name,
    kcu.column_name,
    ccu.table_name AS foreign_table_name,
    ccu.column_name AS foreign_column_name,
    tc.constraint_name
FROM information_schema.table_constraints tc
JOIN information_schema.key_column_usage kcu ON tc.constraint_name = kcu.constraint_name
JOIN information_schema.constraint_column_usage ccu ON tc.constraint_name = ccu.constraint_name
WHERE tc.constraint_type = 'FOREIGN KEY'
  AND tc.table_name IN ('sys_role_menu', 'sys_role_user', 'sys_role_button_permissions')
  AND kcu.column_name = 'role_id';
-- 预期：所有 role_id 外键都指向 auth.roles(id) 或 roles(id)
```

---

## 2. 迁移步骤

> **重要**：以下步骤在 **一个事务** 中执行。任一步骤失败则回滚整个事务。

### 步骤 1：将 sys_role 暴露到 public schema（如尚未）

```sql
-- 检查 sys_role 当前 schema
SELECT table_schema FROM information_schema.tables WHERE table_name = 'sys_role';

-- 如果在非 public schema（如 "your_custom_schema"），执行：
-- ALTER TABLE your_custom_schema.sys_role SET SCHEMA public;

-- 如果已在 public schema，跳过此步
```

**验证**：

```sql
SELECT table_schema, table_name FROM information_schema.tables WHERE table_name = 'sys_role';
-- 预期：table_schema = 'public'
```

### 步骤 2：开启事务，执行核心迁移

```sql
BEGIN;

-- ============================================================
-- 步骤 2.1：记录迁移前的 ID 映射（用于回滚）
-- ============================================================
CREATE TEMP TABLE IF NOT EXISTS _migration_role_id_map ON COMMIT DROP AS
SELECT
    sr.id AS old_sys_role_id,
    ar.id AS new_role_id,
    sr.role_code,
    sr.role_name
FROM sys_role sr
INNER JOIN auth.roles ar ON ar.role_code = sr.role_code;

-- 验证映射完整性
DO $$
DECLARE
    sys_count INTEGER;
    map_count INTEGER;
BEGIN
    SELECT count(*) INTO sys_count FROM sys_role;
    SELECT count(*) INTO map_count FROM _migration_role_id_map;
    IF sys_count != map_count THEN
        RAISE EXCEPTION '映射不完整：sys_role 有 % 条记录，但只匹配到 % 条', sys_count, map_count;
    END IF;
    RAISE NOTICE '映射完整性验证通过：% 条角色记录全部匹配', map_count;
END $$;

-- ============================================================
-- 步骤 2.2：更新 sys_role_menu.role_id
-- ============================================================
UPDATE sys_role_menu srm
SET role_id = map.new_role_id
FROM _migration_role_id_map map
WHERE srm.role_id = map.old_sys_role_id;

-- ============================================================
-- 步骤 2.3：更新 sys_role_user.role_id
-- ============================================================
UPDATE sys_role_user sru
SET role_id = map.new_role_id
FROM _migration_role_id_map map
WHERE sru.role_id = map.old_sys_role_id;

-- ============================================================
-- 步骤 2.4：更新 sys_role_button_permissions.role_id
-- ============================================================
UPDATE sys_role_button_permissions srbp
SET role_id = map.new_role_id
FROM _migration_role_id_map map
WHERE srbp.role_id = map.old_sys_role_id;

-- ============================================================
-- 步骤 2.5：更新 sys_role.id 本身
-- （注意：由于外键约束可能阻止直接 UPDATE，需要先删除再插入）
-- ============================================================

-- 2.5a：临时移除 sys_role 的主键约束（如果有外键引用，先处理）
-- 检查 sys_role 是否有被其他表外键引用
DO $$
DECLARE
    fk_count INTEGER;
BEGIN
    SELECT count(*) INTO fk_count
    FROM information_schema.table_constraints tc
    JOIN information_schema.key_column_usage kcu ON tc.constraint_name = kcu.constraint_name
    JOIN information_schema.constraint_column_usage ccu ON tc.constraint_name = ccu.constraint_name
    WHERE tc.constraint_type = 'FOREIGN KEY'
      AND ccu.table_name = 'sys_role'
      AND ccu.column_name = 'id';

    IF fk_count > 0 THEN
        RAISE NOTICE '发现 % 个外键引用 sys_role.id，需要先处理', fk_count;
    ELSE
        RAISE NOTICE '无外键引用 sys_role.id，可以直接更新';
    END IF;
END $$;

-- 2.5b：更新 sys_role.id 为 auth.roles.id
-- 使用 DELETE + INSERT 方式（因为主键可能被外键引用，UPDATE 可能失败）
-- 先保存 sys_role 的完整数据
CREATE TEMP TABLE _migration_sys_role_data ON COMMIT DROP AS
SELECT
    map.new_role_id AS id,
    sr.role_code,
    sr.role_name,
    sr.description,
    sr.is_system,
    sr.permissions,
    sr.created_at,
    sr.updated_at
FROM sys_role sr
INNER JOIN _migration_role_id_map map ON sr.id = map.old_sys_role_id;

-- 删除旧记录
DELETE FROM sys_role;

-- 插入新记录（使用 auth.roles 的 ID）
INSERT INTO sys_role (id, role_code, role_name, description, is_system, permissions, created_at, updated_at)
SELECT id, role_code, role_name, description, is_system, permissions, created_at, updated_at
FROM _migration_sys_role_data;

-- 验证 sys_role 行数一致
DO $$
DECLARE
    old_count INTEGER;
    new_count INTEGER;
BEGIN
    SELECT count(*) INTO old_count FROM _migration_role_id_map;
    SELECT count(*) INTO new_count FROM sys_role;
    IF old_count != new_count THEN
        RAISE EXCEPTION 'sys_role 行数不一致：迁移前 % 条，迁移后 % 条', old_count, new_count;
    END IF;
    RAISE NOTICE 'sys_role 迁移完成：% 条记录', new_count;
END $$;

-- ============================================================
-- 步骤 2.6：确保 sys_role 在 public schema 且有正确的权限
-- ============================================================
-- 授予 PostgREST 访问权限（supabase_admin / authenticator / anon）
GRANT SELECT ON sys_role TO anon, authenticated, service_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON sys_role_menu TO anon, authenticated, service_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON sys_role_user TO anon, authenticated, service_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON sys_role_button_permissions TO anon, authenticated, service_role;

COMMIT;
```

**事务中验证**（COMMIT 前执行）：

```sql
-- 在 COMMIT 前验证
SELECT 'sys_role' AS tbl, count(*) FROM sys_role
UNION ALL
SELECT 'sys_role_menu', count(*) FROM sys_role_menu
UNION ALL
SELECT 'sys_role_user', count(*) FROM sys_role_user
UNION ALL
SELECT 'sys_role_button_permissions', count(*) FROM sys_role_button_permissions;

-- 验证所有 sys_role.id 在 auth.roles 中存在
SELECT sr.id, sr.role_code
FROM sys_role sr
LEFT JOIN auth.roles ar ON sr.id = ar.id
WHERE ar.id IS NULL;
-- 预期：0 行（所有 sys_role.id 都在 auth.roles 中）
```

---

## 3. 迁移后验证

### 3.1 数据完整性验证

```sql
-- 验证 1：sys_role 和 auth.roles 的 ID 完全一致
SELECT sr.role_code, sr.id AS sys_role_id, ar.id AS auth_role_id
FROM sys_role sr
JOIN auth.roles ar ON ar.role_code = sr.role_code
WHERE sr.id != ar.id;
-- 预期：0 行

-- 验证 2：sys_role_menu.role_id 在 auth.roles 中存在
SELECT srm.id, srm.role_id
FROM sys_role_menu srm
LEFT JOIN auth.roles ar ON srm.role_id = ar.id
WHERE ar.id IS NULL;
-- 预期：0 行

-- 验证 3：sys_role_user.role_id 在 auth.roles 中存在
SELECT sru.user_id, sru.role_id
FROM sys_role_user sru
LEFT JOIN auth.roles ar ON sru.role_id = ar.id
WHERE ar.id IS NULL;
-- 预期：0 行

-- 验证 4：sys_role_button_permissions.role_id 在 auth.roles 中存在
SELECT srbp.id, srbp.role_id
FROM sys_role_button_permissions srbp
LEFT JOIN auth.roles ar ON srbp.role_id = ar.id
WHERE ar.id IS NULL;
-- 预期：0 行

-- 验证 5：行数对比（与迁移前备份一致）
SELECT 'sys_role' AS tbl, (SELECT count(*) FROM sys_role) AS current, (SELECT count(*) FROM backup_sys_role_20260722) AS before
UNION ALL
SELECT 'sys_role_menu', (SELECT count(*) FROM sys_role_menu), (SELECT count(*) FROM backup_sys_role_menu_20260722)
UNION ALL
SELECT 'sys_role_user', (SELECT count(*) FROM sys_role_user), (SELECT count(*) FROM backup_sys_role_user_20260722)
UNION ALL
SELECT 'sys_role_button_permissions', (SELECT count(*) FROM sys_role_button_permissions), (SELECT count(*) FROM backup_sys_role_button_permissions_20260722);
-- 预期：每行 current = before
```

### 3.2 功能验证

```sql
-- 验证 6：RPC 函数 get_menus_for_current_user 正常执行
-- 以 fubw@chinacapg.com（R_USER）的 auth.uid() 测试
SELECT * FROM get_menus_for_current_user();
-- 如果 sys_role_menu 已有数据，应返回菜单列表

-- 验证 7：RPC 函数 set_role_menus 能正常写入
-- 先查一个 role_id
SELECT id, role_code FROM auth.roles LIMIT 1;
-- 然后用返回的 id 测试写入
SELECT set_role_menus(
    p_role_id := '<上面查到的 id>',
    p_menu_ids := ARRAY[]::uuid[]
);
-- 预期：成功执行，无错误
```

### 3.3 前端功能验证

- [ ] 使用 `fubw@chinacapg.com` 登录，确认能看到菜单
- [ ] 使用 R_SUPER 管理员登录，确认能看到全部菜单
- [ ] 进入 `/system/role`，选择一个角色 → 分配菜单 → 保存
- [ ] 重新登录后确认菜单权限变更生效
- [ ] 进入 `/system/role`，分配用户 → 保存 → 确认用户角色变更
- [ ] 进入 `/system/user`，分配角色 → 确认生效

### 3.4 API 验证

```bash
# 验证 FastAPI 角色列表接口
curl -s https://cmrenqrorgrgebmbbcjr.supabase.co/rest/v1/rpc/get_menus_for_current_user \
  -H "apikey: <anon_key>" \
  -H "Authorization: Bearer <jwt_token>"

# 验证后端 IAM 角色 API
curl -s http://localhost:8002/api/v1/iam/roles/list \
  -H "Authorization: Bearer <jwt_token>"
```

---

## 4. 回滚方案

如果迁移后发现问题，按以下步骤回滚：

```sql
BEGIN;

-- 1. 从备份恢复 sys_role
DELETE FROM sys_role;
INSERT INTO sys_role SELECT * FROM backup_sys_role_20260722;

-- 2. 从备份恢复 sys_role_menu
DELETE FROM sys_role_menu;
INSERT INTO sys_role_menu SELECT * FROM backup_sys_role_menu_20260722;

-- 3. 从备份恢复 sys_role_user
DELETE FROM sys_role_user;
INSERT INTO sys_role_user SELECT * FROM backup_sys_role_user_20260722;

-- 4. 从备份恢复 sys_role_button_permissions
DELETE FROM sys_role_button_permissions;
INSERT INTO sys_role_button_permissions SELECT * FROM backup_sys_role_button_permissions_20260722;

COMMIT;

-- 5. 验证回滚成功
SELECT 'sys_role' AS tbl, (SELECT count(*) FROM sys_role) AS current, (SELECT count(*) FROM backup_sys_role_20260722) AS expected
UNION ALL
SELECT 'sys_role_menu', (SELECT count(*) FROM sys_role_menu), (SELECT count(*) FROM backup_sys_role_menu_20260722)
UNION ALL
SELECT 'sys_role_user', (SELECT count(*) FROM sys_role_user), (SELECT count(*) FROM backup_sys_role_user_20260722)
UNION ALL
SELECT 'sys_role_button_permissions', (SELECT count(*) FROM sys_role_button_permissions), (SELECT count(*) FROM backup_sys_role_button_permissions_20260722);
-- 预期：每行 current = expected
```

---

## 5. 升级路径

| 场景 | 处理方式 |
| --- | --- |
| 迁移中某个 UPDATE 失败 | 整个事务自动回滚，检查 `_migration_role_id_map` 的映射是否完整 |
| 迁移后前端仍看不到菜单 | 先检查 `sys_role_menu` 是否有数据；如无，手动调用 `set_role_menus` 为角色分配菜单 |
| 迁移后角色管理页面异常 | 检查后端 FastAPI 返回的 `role.id` 是否与 `auth.roles.id` 一致 |
| 迁移后发现某个角色丢失 | 从 `backup_sys_role_*` 表恢复单个角色 |
| 回滚后仍异常 | 联系 Supabase Support，提供迁移前后备份表数据 |

### 紧急联系人

| 角色             | 联系人                 | 职责                  |
| ---------------- | ---------------------- | --------------------- |
| 后端负责人       | —                      | FastAPI 角色 API 调整 |
| 前端负责人       | —                      | 前端角色相关页面验证  |
| DBA/运维         | —                      | 数据库迁移执行和回滚  |
| Supabase Support | dashboard@supabase.com | 平台级问题            |

---

## 6. 清理

迁移成功且验证通过 7 天后，清理备份表：

```sql
DROP TABLE IF EXISTS backup_auth_roles_20260722;
DROP TABLE IF EXISTS backup_sys_role_20260722;
DROP TABLE IF EXISTS backup_sys_role_menu_20260722;
DROP TABLE IF EXISTS backup_sys_role_user_20260722;
DROP TABLE IF EXISTS backup_sys_role_button_permissions_20260722;
```
