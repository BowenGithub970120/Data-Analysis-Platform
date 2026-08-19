# ADR-020: sys_role.id 与 auth.roles.id 统一方案决策

| 字段           | 值                                         |
| -------------- | ------------------------------------------ |
| **Status**     | Accepted                                   |
| **Date**       | 2026-07-22                                 |
| **Deciders**   | GStack Team                                |
| **Tags**       | auth, roles, database, migration, supabase |
| **Supersedes** | —                                          |

## Context

项目中存在两套角色 ID 体系，导致角色菜单分配**静默失败**：

### 当前架构

```
┌─────────────┐     ┌──────────────────┐     ┌──────────────┐
│  auth.roles  │     │    sys_role       │     │  sys_role_menu│
│  (Supabase)  │     │  (应用层自定义)    │     │               │
├─────────────┤     ├──────────────────┤     ├──────────────┤
│ id (PK)     │     │ id (PK, UUID)    │     │ role_id (FK) │──→ auth.roles.id
│ role_code   │     │ role_code        │     │ menu_id (FK) │──→ sys_menu.id
│ role_name   │     │ role_name        │     └──────────────┘
└─────────────┘     └──────────────────┘
       ↑                    ↑
       │                    │
  sys_role_menu      sys_role_user
  .role_id FK        .role_id FK
```

### 问题根因

| 组件 | 使用的 ID | 来源 |
| --- | --- | --- |
| 前端 `/system/role` 分配菜单 | `sys_role.id`（自生成 UUID） | 后端 FastAPI `/api/v1/iam/roles/*` |
| `sys_role_menu.role_id` 外键 | 指向 `auth.roles.id` | DDL 建表时定义 |
| `sys_role_user.role_id` 外键 | 指向 `auth.roles.id` | DDL 建表时定义 |
| `get_menus_for_current_user` RPC | 从 `sys_role_menu` 查 `role_id` | Supabase RPC |

**断裂点**：前端传入 `sys_role.id`（自生成 UUID），但 `sys_role_menu.role_id` 外键约束要求值必须存在于 `auth.roles` 表中。`sys_role.id` 不在 `auth.roles` 中 → 外键约束拒绝写入 → `set_role_menus` RPC **静默失败**（无错误提示给前端）。

### 影响范围

- **所有用户**登录后看不到菜单（`sys_role_menu` 表为空）
- `/system/role` 分配菜单操作无效果
- 角色-用户关联（`sys_role_user`）同样受影响
- 生产环境已在运行，存在真实用户数据

## Considered Options

### 方案 A：改外键指向 sys_role

将 `sys_role_menu.role_id` 和 `sys_role_user.role_id` 的外键从 `auth.roles` 改为 `sys_role`。

| 优势 | 劣势 |
| --- | --- |
| sys_role 是应用层自主管理，ID 完全可控 | `auth.roles` 是 Supabase Auth 内置表，RLS 策略依赖 `auth.roles` 做权限判断 |
| 不需要动 auth.roles 的数据 | 外键断开后，`get_menus_for_current_user` RPC 需要 JOIN 两次：`sys_role_menu → sys_role → auth.roles` |
| 前端几乎不需要改 | `loadRolesFromDatabase()` 和 `syncFrontendRoutePermissions()` 已经用 `auth.roles` 的 ID，改了外键后这里也要改 |
|  | Supabase 生态的未来升级可能重新依赖 `auth.roles`，增加迁移风险 |

### 方案 B：让 sys_role.id 使用 auth.roles.id（统一 ID）

将 `sys_role.id` 改为使用与 `auth.roles.id` 相同的值，使两表共享同一套 ID。

| 优势 | 劣势 |
| --- | --- |
| **外键自然对齐**：`sys_role_menu.role_id` 和 `sys_role_user.role_id` 不变，数据写入直接生效 | 需要数据迁移：将现有 `sys_role` 记录的 ID 替换为对应 `auth.roles` 的 ID |
| **RLS 兼容**：Supabase RLS 策略可以直接用 `auth.roles` 的 ID 做判断 | `sys_role` 表当前不在 public schema，需要暴露给 PostgREST |
| **前端改动最小**：`sys_role_menu` 写入只需用正确的 ID（后端 FastAPI 返回 `auth.roles.id`） | 后端 FastAPI 创建角色时需要同步在 `auth.roles` 中创建记录，或改为使用 `auth.roles` 的 ID |
| **零 JOIN 额外开销**：所有关联表直接引用同一个 ID | 依赖 `auth.roles` 的生命周期：删除角色时需要同步处理 |
| **架构更干净**：消除「两个角色表」的认知负担 |  |

### 方案 C：不统一，加中间适配层

在 RPC 和前端之间加一层映射，`set_role_menus` 接受 `sys_role.id` 后内部通过 `role_code` 查找 `auth.roles.id` 再写入。

| 优势         | 劣势                                               |
| ------------ | -------------------------------------------------- |
| 无需数据迁移 | 治标不治本，只是把静默失败变成显式错误             |
| 改动最小     | 增加额外的 JOIN 查询，每次菜单分配多一次数据库查询 |
|              | 增加了系统复杂度和维护负担                         |
|              | 未来每次涉及角色的功能都要记得做映射               |

## Decision

**选择方案 B：让 sys_role.id 使用 auth.roles.id。**

### 核心理由

1. **解决根因而非症状** — 方案 A 和 C 都是绕过问题，方案 B 从源头消除 ID 不一致
2. **Supabase 生态对齐** — `auth.roles` 是 Supabase Auth 的原生概念，RLS 策略、未来功能升级都依赖它。与 Supabase 生态对齐是最低长期维护成本的选择
3. **外键自然生效** — 迁移后所有现有外键约束（`sys_role_menu.role_id`、`sys_role_user.role_id`）无需修改
4. **前端改动范围可控** — 主要是让后端 FastAPI 返回正确的 ID，前端角色查询逻辑基本不变
5. **方案 A 的隐藏成本** — 改外键指向 `sys_role` 后，`syncFrontendRoutePermissions()` 中 `from('roles').select('id, role_code')` 要改成查 `sys_role`，但 `sys_role` 不在 public schema（没有暴露给 PostgREST），这意味着前端直连 Supabase 的查询全部要改走 RPC 或后端 API

### 具体方案

```
目标架构（方案 B）：

┌──────────────────────┐
│     auth.roles        │  ← Supabase Auth 原生表（权威角色源）
│  (public schema)      │
├──────────────────────┤
│ id (PK)              │──┐
│ role_code            │  │
│ role_name            │  │
└──────────────────────┘  │
                          │ 同一 ID
┌──────────────────────┐  │
│     sys_role           │  │
│  (public schema)       │  │
├──────────────────────┤  │
│ id (PK) ←─────────────┘│
│ role_code              │
│ role_name              │
│ description            │
│ is_system              │
│ permissions            │
│ created_at / updated_at│
└──────────────────────┘
       ↑
       │ role_id FK (指向 auth.roles.id = sys_role.id)
       │
┌──────┴───────────┐  ┌──────────────────┐
│  sys_role_menu    │  │  sys_role_user    │
├──────────────────┤  ├──────────────────┤
│ role_id (FK)     │  │ role_id (FK)      │
│ menu_id (FK)     │  │ user_id (FK)      │
└──────────────────┘  └──────────────────┘
```

## Consequences

### 正面

- **sys_role_menu 写入立即生效**：前端传入的 role_id 就是 auth.roles.id，外键约束自然满足
- **用户登录后能看到菜单**：`get_menus_for_current_user` RPC 能正确 JOIN 出菜单
- **sys_role_user 关联生效**：角色-用户分配正常工作
- **架构简化**：不再有两套角色 ID 的认知负担
- **Supabase RLS 兼容**：RLS 策略可继续基于 auth.roles 编写

### 负面

- **数据迁移风险**：需要修改 `sys_role` 表的 ID 值，涉及 `sys_role_menu`、`sys_role_user`、`sys_role_button_permissions` 等关联表
- **后端 FastAPI 需调整**：创建角色时需要确保 `auth.roles` 中有对应记录（通过 Supabase Auth Admin API 或直接写入 auth.roles）
- **sys_role 表需暴露到 public schema**：PostgREST 需要能访问该表
- **auth.roles 成为权威角色源**：删除角色时必须同步处理 auth.roles 和 sys_role

### 缓解措施

- 迁移在事务中执行，失败自动回滚
- 迁移前完整备份所有受影响表
- 提供逐步验证命令，每步确认后再执行下一步
- 回滚方案已编写，可在 15 分钟内恢复
- 迁移窗口选在低峰期，预计停机 < 10 分钟

## References

- [ADR-001: Supabase Auth 选型决策](./ADR-001-supabase-auth.md)
- [迁移 Runbook](../runbooks/role-id-unification-migration.md)
- [变更影响说明](../changelog/role-id-unification-change-notice.md)
- Supabase Auth Roles 文档: https://supabase.com/docs/guides/auth/custom-claims-and-role-based-access-control
