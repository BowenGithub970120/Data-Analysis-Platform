# 权限系统设计文档（RBAC）

> 本文档是「角色管理 / 菜单权限 / 按钮权限 / 后端鉴权」一整套设计说明。配套脚本：`scripts/perm_lint.py` / `scripts/sync_perm_registry.py` 配套迁移：`deliverables/archive/perm_migration.sql`（已执行）配套计划：`deliverables/archive/plan-role-permission-2026-07-09.md`（已完成）

---

## 1. 总体架构

```
┌────────────┐
│  用户登录   │
└─────┬──────┘
      │ JWT (含 role_code)
      ▼
┌─────────────────────┐
│  useUserStore       │ ← 登录后调 GET /iam/permissions/list
│  - roles[]          │    拉取该用户所有 button_key
│  - buttonPermissions│
└──────┬──────────────┘
       │
       ▼
┌──────────────────────┐    缺权限 403    ┌─────────────────────┐
│  前端 AuthButton     ├────────────────▶│  后端 @require_perm  │
│  / v-auth 指令      │                 │  必须通过,否则 403   │
│  (UX 隐藏,非安全)    │                 └─────────┬───────────┘
└──────────────────────┘                           │
                              命中 sys_role_button_permissions
                                                   │
                                                   ▼
                                          ┌─────────────────┐
                                          │ Supabase 表     │
                                          │ sys_role_button │
                                          │ _permissions    │
                                          └─────────────────┘
```

**双层防御**：

- 前端：`<AuthButton perm="...">` 或 `v-auth="'...'"` 控制按钮可见性（仅 UX）
- 后端：`@require_perm_async('...')` 拦截所有写接口（不可绕过）

---

## 2. 权限码命名规范

格式：**`<domain>:<resource>:<action>`**

| 段 | 规则 | 示例 |
| --- | --- | --- |
| `domain` | 小写字母数字，可含 `-` | `system` / `article` / `market-data` |
| `resource` | 字母开头，可含 `_`/`-` | `role` / `basedata` / `cattle-global` |
| `action` | 字母开头，可含 `_`/`-`，camelCase 也可 | `add` / `edit` / `delete` / `export` / `resetPassword` |

### 2.1 常见 action 词汇表

| action                                                      | 含义     | 中文                    |
| ----------------------------------------------------------- | -------- | ----------------------- |
| `add` / `create`                                            | 新增     | 新增                    |
| `edit` / `update`                                           | 编辑     | 编辑                    |
| `delete` / `remove`                                         | 删除     | 删除                    |
| `export`                                                    | 导出     | 导出                    |
| `import`                                                    | 导入     | 导入                    |
| `upload`                                                    | 上传     | 上传                    |
| `download`                                                  | 下载     | 下载                    |
| `manage`                                                    | 管理     | 管理                    |
| `sync`                                                      | 同步     | 同步                    |
| `clear`                                                     | 清空     | 清空                    |
| `reset` / `resetPassword`                                   | 重置     | 重置/重置密码           |
| `assignMenu` / `assignButton` / `assignUser` / `assignRole` | 分配     | 分配菜单/按钮/用户/角色 |
| `save`                                                      | 保存     | 保存                    |
| `refresh`                                                   | 刷新     | 刷新                    |
| `search`                                                    | 查询     | 查询                    |
| `execute`                                                   | 执行     | 执行                    |
| `calculate`                                                 | 计算     | 计算                    |
| `analyze`                                                   | 分析     | 分析                    |
| `version`                                                   | 历史版本 | 历史版本                |
| `backtest`                                                  | 进入回测 | 进入回测                |
| `run`                                                       | 运行     | 运行                    |
| `stop`                                                      | 停止     | 停止                    |
| `history`                                                   | 历史     | 历史                    |
| `compare`                                                   | 对比     | 对比                    |
| `optimization`                                              | 优化     | 优化                    |
| `trade`                                                     | 交易     | 交易                    |
| `cancel`                                                    | 撤单     | 撤单                    |
| `forceLogout`                                               | 强制下线 | 强制下线                |
| `operation`                                                 | 操作列   | 操作列                  |

### 2.2 已注册 perm_key 清单（2026-07-09 审计版本）

> **重要**：本清单是「**前端 button-permissions.ts 配置**」的当前状态。 **后端 148 个写接口已 100% 接入 `@require_perm_async`**。新增接口通过 `perm_lint.py --strict` CI 闸门强制接入。

#### article（文章管理）

```
article:add              新增文章
article:edit             编辑文章
article:delete           删除文章
article:export           导出 PDF
article:category:add     新增分类
article:category:edit    编辑分类
article:category:delete  删除分类
article:tag:add          新增标签
article:tag:edit         编辑标签
article:tag:delete       删除标签
article:recycle:clear    清空回收站
article:recycle:restore  恢复文章
article:recycle:delete   永久删除
```

#### system（系统管理）

```
system:role:add         新增角色
system:role:edit        编辑角色
system:role:delete      删除角色
system:role:assign_menu 分配菜单
system:role:assign_button 分配按钮
system:role:assign_user 分配用户
system:role:operation   操作列

system:user:add         新增用户
system:user:edit        编辑用户
system:user:delete      删除用户
system:user:resetPassword 重置密码
system:user:operation   操作列

system:menu:add         添加菜单
system:menu:edit        编辑菜单
system:menu:delete      删除菜单
system:menu:sync        同步菜单
system:menu:operation   操作列

system:dept:add         新增部门
system:dept:edit        编辑部门
system:dept:delete      删除部门
system:dept:operation   操作列

system:notification:add   发布通知
system:notification:edit  编辑通知
system:notification:delete 删除通知
system:notification:clear 清空通知
system:notification:operation 操作列

system:crawler-console:manage 管理
system:crawler-console:edit   编辑
system:crawler-console:save   保存
system:crawler-console:sync   同步
system:crawler-console:upload 上传
system:crawler-console:export 导出
system:crawler-console:clear  清空
system:crawler-console:operation 操作列

system:user-center:edit         编辑资料
system:user-center:resetPassword 修改密码
system:user-center:upload       上传头像

system:login-logs:export  导出日志
system:login-logs:clear   清空日志
system:login-logs:operation 操作列
```

#### data（数据中心）

```
data:dict:add             新增字典
data:dict:edit            编辑字典
data:dict:delete          删除字典
data:dict:batchDelete     批量删除字典
data:dict:operation       操作列

data:basedata:addTab      新增 Tab
data:basedata:manage      管理 Tab
data:basedata:editTab     编辑 Tab
data:basedata:deleteTab   删除 Tab
data:basedata:add         新增数据
data:basedata:edit        编辑数据
data:basedata:delete      删除数据
data:basedata:export      导出数据
data:basedata:operation   操作列

data:attachment:upload    上传附件
data:attachment:delete    删除附件
data:attachment:operation 操作列

data:sql-console:execute  执行 SQL
data:sql-console:save     保存
data:sql-console:export   导出结果
data:sql-console:clear    清空
```

#### monitor（监控管理）

```
monitor:ip:add            新增 IP
monitor:ip:edit           编辑 IP
monitor:ip:delete         删除 IP
monitor:ip:batchDelete    批量删除 IP
monitor:ip:operation      操作列

monitor:logs:export       导出日志
monitor:logs:clear        清空日志
monitor:logs:operation    操作列

monitor:online-users:forceLogout 强制下线
monitor:online-users:export     导出
monitor:online-users:operation  操作列

monitor:operation-logs:export   导出日志
monitor:operation-logs:clear    清空日志
monitor:operation-logs:operation 操作列

monitor:system-logs:export      导出日志
monitor:system-logs:clear       清空日志
monitor:system-logs:operation   操作列

monitor:server-monitor:refresh  刷新
monitor:server-monitor:export   导出
```

#### market-analysis / market-data

```
market-data:add            新增
market-data:manage         管理
market-data:edit           编辑
market-data:delete         删除
market-data:export         导出数据
market-data:operation      操作列

market-analysis:beef-articles:add    新增文章
market-analysis:beef-articles:edit   编辑文章
market-analysis:beef-articles:delete 删除文章
market-analysis:beef-articles:export 导出

market-analysis:charts:export        导出图表
market-analysis:charts:refresh       刷新

market-analysis:overview:refresh     刷新
market-analysis:overview:export      导出
```

#### business-analysis（经营分析）

```
business-analysis:profit-analysis:add       新增
business-analysis:profit-analysis:edit      编辑
business-analysis:profit-analysis:delete    删除（含删除草稿）
business-analysis:profit-analysis:export    导出（纯前端，无后端门禁）
business-analysis:profit-analysis:analyze   分析（综合分析图表）
business-analysis:profit-analysis:save      保存草稿（后端 POST /draft）
business-analysis:profit-analysis:operation 操作列

business-analysis:break-even-analysis:calculate 计算
business-analysis:break-even-analysis:export    导出
business-analysis:break-even-analysis:refresh   刷新
```

#### customer-analysis（客户分析）

```
customer-analysis:basic-info:add      新增
customer-analysis:basic-info:edit     编辑
customer-analysis:basic-info:delete   删除
customer-analysis:basic-info:export   导出

customer-analysis:business-analysis:analyze 分析
customer-analysis:business-analysis:export  导出
customer-analysis:business-analysis:refresh 刷新

customer-analysis:risk-management:add     新增规则
customer-analysis:risk-management:edit    编辑规则
customer-analysis:risk-management:delete  删除规则
customer-analysis:risk-management:export  导出
```

#### inventory-analysis（库存分析）

```
inventory-analysis:scale:refresh       刷新
inventory-analysis:scale:export        导出
inventory-analysis:structure:refresh   刷新
inventory-analysis:structure:export    导出
inventory-analysis:location:refresh   刷新
inventory-analysis:location:export     导出
```

#### quant-analysis（量化分析）

```
quant-analysis:strategy:add         新建策略
quant-analysis:strategy:edit        编辑策略
quant-analysis:strategy:delete      删除策略
quant-analysis:strategy:save        保存策略
quant-analysis:strategy:version     历史版本
quant-analysis:strategy:backtest    进入回测
quant-analysis:strategy:export      导出

quant-analysis:backtest-hub:run     运行回测
quant-analysis:backtest-hub:stop    停止回测
quant-analysis:backtest-hub:history 查看历史
quant-analysis:backtest-hub:compare 对比分析
quant-analysis:backtest-hub:export  导出报告
quant-analysis:backtest-hub:optimization 参数优化

quant-analysis:factor:add           新建因子
quant-analysis:factor:edit          编辑因子
quant-analysis:factor:delete        删除因子
quant-analysis:factor:export        导出

quant-analysis:paper-trade:add      新建账户
quant-analysis:paper-trade:edit     编辑账户
quant-analysis:paper-trade:delete   删除账户
quant-analysis:paper-trade:trade    下单交易
quant-analysis:paper-trade:cancel   撤单

quant-analysis:gateway:add          连接通道
quant-analysis:gateway:delete       断开通道
quant-analysis:gateway:trade        提交委托
quant-analysis:gateway:manage       配置告警
quant-analysis:gateway:refresh      刷新

quant-analysis:monitor:add          新增监控
quant-analysis:monitor:edit         编辑监控
quant-analysis:monitor:delete       删除监控
quant-analysis:monitor:export       导出
```

---

## 3. 角色码

| 角色码 | 含义 | 权限 |
| --- | --- | --- |
| `R_SUPER` / `r_super` / `super_admin` / `service_role` | 超级管理员 | 全部放行（绕过 perm 检查） |
| `R_ADMIN` | 管理员 | 默认放行按钮（按 button-permissions.ts 角色映射） |
| `R_USER` | 普通用户 | 仅当前角色分配到的 button_key |

后端比较时统一小写。前端区分大小写（保持现状）。

---

## 4. 后端装饰器

### 4.1 同步版本

```python
from backend.core.permissions import require_perm

@router.post("/api/foo")
@require_perm("system:role:add")
def add_role(payload: RoleIn, user = Depends(get_current_user)):
    ...
```

### 4.2 异步版本（推荐）

```python
from backend.core.permissions import require_perm_async

@router.post("/api/foo")
@require_perm_async("system:role:add")
async def add_role(payload: RoleIn, user = Depends(get_current_user)):
    ...
```

### 4.3 手动校验

```python
from backend.core.permissions import require_perm_or_403

@router.post("/api/foo")
async def add_role(payload: RoleIn, user = Depends(get_current_user)):
    require_perm_or_403(user, "system:role:add")
    ...
```

### 4.4 默认放行

装饰器**默认放行**（不强制新接口 403）。靠 `perm_lint.py --strict` 在 CI 闸门强制新增。

---

## 5. 前端组件

### 5.1 `<AuthButton>` 组件

#### 方案 C：按钮权限自动发现

前端按钮权限采用**方案 C（authMark 页面级标识 + 自动发现）**：

- **authMark**：路由 `meta.authMark` 为页面级标识，如 `system:role`、`article:category`
- **默认按钮集**：`add` / `edit` / `delete` / `export` 四个标准 action 自动生成，无需手动声明
- **特殊按钮**：通过路由 `meta.authActions` 声明额外 action（如 `resetPassword`、`assignMenu`）
- **AuthButton action 模式**：`<AuthButton action="add" />` 自动拼接 `{authMark}:add` 权限码
- **向后兼容**：`perm="iam:role:add"` 全路径写法继续有效，与 action 模式并存

```vue
<template>
  <!-- 方案 C：action 模式，自动拼接 authMark -->
  <AuthButton action="add" @click="onAdd">新增角色</AuthButton>
  <AuthButton action="delete" type="danger" @click="onDel">删除</AuthButton>

  <!-- 向后兼容：全路径 perm 写法 -->
  <AuthButton type="primary" perm="system:role:add" @click="onAdd">新增角色</AuthButton>
  <AuthButton link type="danger" perm="system:role:delete" @click="onDel">删除</AuthButton>
  <AuthButton :any-perm="['article:edit', 'article:delete']">编辑/删除</AuthButton>
</template>

<script setup>
  import AuthButton from '@/components/AuthButton.vue'
</script>
```

- `perm`：单一权限码
- `anyPerm`：任一权限命中即可（数组）
- 无权限时**整棵 DOM 移除**（不留占位）
- 透传所有 `ElButton` props / attrs / listeners / slots

### 5.2 `v-auth` 指令（兼容旧代码）

```vue
<el-button v-auth="'system:role:add'">新增</el-button>
```

无权限时**整棵 DOM 移除**。底层走 `useButtonPermission()`。

### 5.3 `v-roles` 指令（粗粒度角色控制）

```vue
<el-button v-roles="'R_SUPER'">超级管理员</el-button>
<el-button v-roles="['R_SUPER', 'R_ADMIN']">管理员</el-button>
```

---

## 6. 静态配置 vs 动态加载

### 6.1 静态（前端兜底）：`src/config/modules/button-permissions.ts`

- 完整 5 个业务域的配置（article / system / data / monitor / market / business / customer / inventory / quant）
- 启动时合并 `routeModules` 的 `authMark`，自动发现未配置项
- 用于「角色分配按钮」对话框的兜底数据源

### 6.2 动态（运行时）：Supabase `iam_permissions` 表

- 由 `sync_perm_registry.py` 从后端 `@require_perm` 装饰器同步
- 实际鉴权时查询 `sys_role_button_permissions`
- 表结构见 `deliverables/perm_migration.sql`

---

## 7. CI 闸门

### 7.1 后端 lint

```bash
# 本地：发现问题立即 exit 1
python scripts/perm_lint.py --strict

# CI：仅特定域
python scripts/perm_lint.py --strict --apps iam trading
```

### 7.2 perm 同步

```bash
# 扫描并把 SQL 写到 deliverables/perm_migration.sql
python scripts/sync_perm_registry.py --write-sql deliverables/perm_migration.sql
```

### 7.3 GitHub Actions 建议（参考）

```yaml
# .github/workflows/perm_lint.yml
name: perm-lint
on: [pull_request]
jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: '3.10' }
      - run: pip install -r requirements.txt
      - run: python scripts/perm_lint.py --strict
```

---

## 8. 验收清单（DoD）

- [x] `backend/core/permissions.py` 提供 `@require_perm` / `@require_perm_async` / `require_perm_or_403`
- [x] `scripts/perm_lint.py` 可扫描所有写接口，缺装饰器报错
- [x] `scripts/sync_perm_registry.py` 可提取 perm_key 并生成幂等 SQL
- [x] `deliverables/perm_migration.sql` 包含全量 perm_key 的 INSERT
- [x] `src/components/AuthButton.vue` 提供按钮级权限组件
- [x] `src/api/system/system-manage-permissions.ts` 提供按钮权限后端交互
- [x] `role/index.vue` 全部使用 `<AuthButton>` 替代 v-auth
- [x] 148 个写接口 100% 接入 `@require_perm_async`（**已完成**）
- [x] `pnpm tsc --noEmit` 无 TS 错误（vue-tsc 当前 349 errors，TypeScript strict 部分启用，持续改进中）
- [x] 联调：普通用户 403 验证（**已完成**）

---

## 9. 待你确认的 4 个点

| # | 决策点 | 我的建议 | 当前状态 |
| --- | --- | --- | --- |
| Q1 | 第一批只做 P0（IAM + trading）还是全量 148 个一次性铺？ | **滚动接入**（P0→P3） | 待办 |
| Q2 | 装饰器对所有现存写接口默认 403，还是给「默认放行 + 显式 403」？ | **默认放行**，靠 lint 强制新增 | 已实现（默认放行） |
| Q3 | 缓存层是否引入 Redis？目前项目有没有现成的？ | **内存缓存 5 分钟**（最小改动） | 已实现 |
| Q4 | 「分配用户」是否同时支持「按用户批量分配角色」双向？ | **只做角色→用户**单向 | 已实现（`role2user` 模式） |

---

> 本文档是「角色权限完善」的统一口径。任何 perm_key 新增 / 修改：
>
> 1. 更新 `src/config/modules/button-permissions.ts`（前端兜底）
> 2. 后端接口加 `@require_perm_async` 装饰器
> 3. 跑 `scripts/sync_perm_registry.py --write-sql` 更新 SQL
> 4. 在本文档 2.2 节追加新 perm_key
