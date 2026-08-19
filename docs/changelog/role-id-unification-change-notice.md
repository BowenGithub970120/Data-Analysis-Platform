# 变更通知：sys_role.id 与 auth.roles.id 统一

| 字段             | 值                                                           |
| ---------------- | ------------------------------------------------------------ |
| **变更编号**     | CHG-020                                                      |
| **关联 ADR**     | [ADR-020](../ADR/ADR-020-role-id-unification.md)             |
| **关联 Runbook** | [迁移 Runbook](../runbooks/role-id-unification-migration.md) |
| **发布日期**     | 2026-07-22                                                   |
| **生效日期**     | TBD（迁移窗口确定后更新）                                    |
| **严重程度**     | 🟡 Medium — 需要协调，但影响范围可控                         |

---

## 变更摘要

将 `sys_role.id` 统一为 `auth.roles.id`，解决角色菜单分配**静默失败**的问题。

**一句话**：现在 `sys_role` 表的主键 ID 将直接使用 Supabase Auth 内置 `auth.roles` 表的 ID，两表共享同一套 ID。

---

## 为什么做这个变更？

### 当前问题

用户在 `/system/role` 页面为角色分配菜单后，**菜单永远不会生效**。原因是：

```
前端传入的 role_id = sys_role.id（自生成 UUID）
       ↓
sys_role_menu.role_id 外键 → auth.roles.id
       ↓
sys_role.id ≠ auth.roles.id → 外键约束拒绝写入 → 静默失败
```

这导致**所有用户**登录后都看不到菜单，因为 `sys_role_menu` 表始终为空。

### 修复方式

让 `sys_role.id` 使用 `auth.roles.id` 的值，使外键约束自然满足。详见 [ADR-020](../ADR/ADR-020-role-id-unification.md)。

---

## 谁需要关注？

| 角色 | 需要做什么 | 截止时间 | 优先级 |
| --- | --- | --- | --- |
| **后端开发者** | 检查 FastAPI `/api/v1/iam/roles/*` 返回的 `role.id` 是否与 `auth.roles.id` 一致 | 迁移前 | 🔴 必须 |
| **前端开发者** | 确认 `role-permission-dialog.vue` 中传给 `saveRoleMenuList` 的 `p_role_id` 是 `auth.roles.id` | 迁移前 | 🔴 必须 |
| **运维/DBA** | 按 Runbook 执行数据库迁移 | 迁移窗口 | 🔴 必须 |
| **QA/测试** | 按测试清单验证角色管理全流程 | 迁移后 | 🟡 重要 |
| **产品经理** | 知悉变更，无操作 | — | 🟢 信息 |

---

## 具体变更内容

### 数据库变更

| 变更                                         | 说明                                   |
| -------------------------------------------- | -------------------------------------- |
| `sys_role` 表暴露到 public schema            | 当前可能在其他 schema，需迁移到 public |
| `sys_role.id` 值替换                         | 从自生成 UUID 替换为 `auth.roles.id`   |
| `sys_role_menu.role_id` 值替换               | 关联更新为新 ID                        |
| `sys_role_user.role_id` 值替换               | 关联更新为新 ID                        |
| `sys_role_button_permissions.role_id` 值替换 | 关联更新为新 ID                        |
| 外键约束                                     | **不变**（继续指向 auth.roles）        |

### 后端 FastAPI 需要检查

`/api/v1/iam/roles/*` 接口返回的角色 `id` 字段需要是 `auth.roles.id`（即 `sys_role.id`）。

当前代码流程：

1. 创建角色 → 后端生成 UUID 作为 `sys_role.id`
2. 返回给前端

**变更后流程**：

1. 创建角色 → 先在 `auth.roles` 中创建记录（通过 Supabase Auth Admin API 或直接 INSERT），获取其 `id`
2. 用 `auth.roles.id` 作为 `sys_role.id` 插入 `sys_role`
3. 返回 `auth.roles.id` 给前端

**需要检查的文件**：

- 后端 `api/v1/iam/roles.py`（或类似路径）中的 `create_role` / `update_role` 逻辑

### 前端需要确认

| 文件 | 关注点 | 需要改动？ |
| --- | --- | --- |
| `src/api/system/system-manage-roles.ts` | `getCurrentRoleMenus()` 用 `supabase.from('sys_role_menu')` 查，传入 `role_id` | 确认 `role_id` 来源是后端返回的 `id`（即 `auth.roles.id`） |
| `src/api/system/system-manage-menus.ts` | `saveRoleMenuList()` 调用 `set_role_menus` RPC，传入 `p_role_id` | 确认传入的 `p_role_id` 是正确的 `auth.roles.id` |
| `src/views/system/role/modules/role-permission-dialog.vue` | `props.roleId` 传给 `saveRoleMenuList` | 确认 `roleId` 来自后端 `IamRoleResponse.id` |
| `src/config/supabase.config.ts` | `loadRolesFromDatabase()` 从 `roles` 表加载 ID | **无需改动**，已经在查 `auth.roles` |
| `src/api/auth/auth.ts` | `fetchGetUserInfo()` 通过 `sys_role_user` 查角色 | **无需改动**，但迁移后 role_id 值会变 |
| `src/hooks/usePermission.ts` | `fetchCurrentUser()` 通过 `sys_role_user` 查角色 | **无需改动** |

**关键确认**：`role-permission-dialog.vue` 中的 `props.roleId` 是从后端 `/api/v1/iam/roles/list` 返回的 `IamRoleResponse.id`。迁移后这个 `id` 必须是 `auth.roles.id`。

### 不受影响的部分

- RPC 函数 `get_menus_for_current_user` — 逻辑不变，只是现在能查到数据了
- RPC 函数 `set_role_menus` — 逻辑不变，外键约束现在能满足了
- Supabase RLS 策略 — 不变
- 前端路由守卫、`v-roles` 指令、`v-auth` 指令 — 不变
- 用户登录流程 — 不变

---

## 时间线

| 阶段              | 时间            | 负责人     | 状态      |
| ----------------- | --------------- | ---------- | --------- |
| 方案评审（ADR）   | 2026-07-22      | 架构师     | ✅ 完成   |
| 迁移 Runbook 编写 | 2026-07-22      | 技术文档师 | ✅ 完成   |
| SRE 风险评估      | 2026-07-22      | SRE 工程师 | 🔲 进行中 |
| 测试策略制定      | 2026-07-22      | 测试专家   | 🔲 进行中 |
| 后端代码检查/修改 | TBD             | 后端开发者 | ⬜ 待开始 |
| 前端代码确认      | TBD             | 前端开发者 | ⬜ 待开始 |
| 数据库迁移执行    | TBD（低峰窗口） | 运维/DBA   | ⬜ 待开始 |
| 迁移后验证        | 迁移后 1 小时内 | QA + 运维  | ⬜ 待开始 |
| 生产监控          | 迁移后 7 天     | 运维       | ⬜ 待开始 |

---

## 风险和缓解

| 风险 | 概率 | 影响 | 缓解措施 |
| --- | --- | --- | --- |
| 迁移中数据不一致 | 低 | 高 | 事务内执行，失败自动回滚 |
| 后端返回的 role.id 与 auth.roles.id 不一致 | 中 | 高 | 迁移前代码审查确认 |
| 前端缓存了旧 role_id | 低 | 中 | 迁移后清理浏览器缓存 |
| sys_role 不在 public schema 导致 PostgREST 不可见 | 低 | 中 | 迁移步骤中包含 schema 检查和调整 |

---

## 验证方式

迁移完成后，按以下清单验证：

- [ ] `fubw@chinacapg.com`（R_USER）登录后能看到菜单
- [ ] R_SUPER 管理员登录后能看到全部菜单
- [ ] `/system/role` → 分配菜单 → 保存 → 刷新 → 菜单权限保持
- [ ] `/system/role` → 分配用户 → 保存 → 用户获得角色
- [ ] `/system/user` → 分配角色 → 保存 → 生效
- [ ] 新建角色 → 分配菜单 → 新角色用户登录 → 看到菜单
- [ ] 删除角色 → 原角色用户登录 → 菜单正确消失

---

## 问题反馈

如有疑问或发现问题，请在团队群中 @后端负责人 或 @运维负责人，或在对应 ADR/Runbook 下添加评论。
