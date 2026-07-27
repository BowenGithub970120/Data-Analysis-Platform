## 角色分配双写统一（2026-07-27）

### 问题
`/system/user` 的"赋予角色"改 `app_users.role_id`（单角色），`/system/role` 的"分配用户"写 `sys_role_user`（多对多），两菜单数据不互通。

### 修复
- `src/views/system/user/modules/user-role-dialog.vue`：单选→多选，直接操作 `sys_role_user` 表
- 与 `role-assign-users-dialog.vue` 对齐，两边操作同一张表，数据互通
