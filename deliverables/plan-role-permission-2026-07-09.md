# 角色管理 · 菜单权限 + 按钮权限 完善方案（Plan）

> **本方案只规划，不动代码**。确认后再进入实施。

**日期**：2026-07-09
**工作流**：系统设计（工作流 2）+ 部署前检查（工作流 4 雏形）
**参与成员**：Archi（架构师）/ Rex（SRE）/ Tessa（测试）/ Docu（文档）

---

## 1. 目标与边界

### 1.1 目标
让「角色管理」对菜单权限、按钮权限、API 鉴权做到 **UI 可配 + 后端强制 + 自动覆盖新接口** 三件套。

### 1.2 范围
| # | 范围 | 入选 | 说明 |
|---|------|------|------|
| 1 | 菜单权限：树形 + 父子联动 + 半选 | ✅ | role-permission-dialog 当前 check-strictly |
| 2 | 按钮权限：按菜单分组 + 动态加载 | ✅ | 不再读静态 BUTTON_PERMISSION_CONFIG |
| 3 | 角色→用户：新增「分配用户」入口 | ✅ | 反向批量分配 |
| 4 | 后端 IAM 路由 + 按钮级 API 鉴权 | ✅ | 关闭前端 v-auth 单点防护的安全漏洞 |
| 5 | 新接口自动接入鉴权（开发态强制） | ✅ | 用户明确要求"新开发后自动加上" |
| 6 | 全数据走 Supabase | ✅ | 沿用现状，不切到后端 SQLite IAM |
| 7 | 旁路：不影响 GET 路由、登录、健康检查 | ✅ | GET 仍只校验登录态；登录/健康免鉴权 |

### 1.3 非目标（不做）
- 不重写前端项目布局、不重构路由注册机制
- 不引入新 ORM / 新中间件
- 不动 IAM 自建 DDD 体系（`backend/src/apps/iam`），仅复用其 `_is_admin` 模式的精神
- 不实现字段级权限（field_perm 已存在，本次不展开）

---

## 2. 现状摘要（基于调研）

### 2.1 数据模型（Supabase）
```
roles                (role_id, role_code, role_name, enabled)
sys_menu             (id, parent_id, path, type[menu/folder/button], meta)
sys_role_menu        (role_id, menu_id)              ← 角色↔菜单 多对多
sys_role_button_permissions (role_id, button_key)   ← 角色↔按钮
app_users            (auth_user_id, role_id[])       ← 用户↔角色
```

### 2.2 前端
- 菜单权限：路由 `meta.roles` + `useUserStore` + `MenuProcessor`
- 按钮权限：`v-auth="'system:role:add'"` 指令，key 来源 `src/config/modules/button-permissions.ts` 静态配置
- 角色 UI：已有列表 / 新增 / 编辑 / 删 / 分配菜单 / 分配按钮

### 2.3 后端（`backend/core/auth.py`）
- `Depends(get_current_user)` — 登录态校验
- `get_current_super_user` — 超级用户
- **没有 `@require_perm` 装饰器**
- IAM 写操作内用 `_is_admin(_user)` 硬编码管理员判断
- 业务接口（trading / strategy / datacenter / scheduler / inventory …）**只校验登录，不校验权限**

### 2.4 业务写接口规模
扫描结果：**约 165 条写接口**，跨 18 个业务域（IAM / article / crm / business / inventory / datacenter / scheduler / strategies / backtest / trading / monitor / market-data / macro-analysis / crawler / llm-settings / ollama / code-gen / futures-discount）

### 2.5 关键缺口
1. 后端接口 **无按钮级鉴权**（前端 v-auth 只是 UX 隐藏，绕过即越权）
2. 按钮 key **硬编码在 TS 文件**，新增按钮要改代码
3. 菜单分配 **父子独立勾选**（`check-strictly`），不符合用户直觉
4. **无角色↔用户正向入口**（只能在 user 端反向给单用户改 role）
5. **新接口不会自动接入**鉴权，全靠人肉加装饰器

---

## 3. 数据流图

```
┌────────────┐
│  用户登录   │
└─────┬──────┘
      │ JWT (含 role_code)
      ▼
┌─────────────────────┐
│  useUserStore       │ ← 登录后调 /iam/permissions/list
│  - roles[]          │    拉取该用户所有 button_key
│  - buttonPermissions│
└──────┬──────────────┘
       │
       ▼
┌──────────────────────┐    缺权限 403    ┌─────────────────────┐
│  前端 v-auth / AuthBtn├────────────────▶│  后端 @require_perm  │
│  仅 UX,非安全        │                 │  必须通过,否则 403   │
└──────────────────────┘                 └─────────┬───────────┘
                                                   │
                              命中 sys_role_button_permissions
                                                   │
                                                   ▼
                                          ┌─────────────────┐
                                          │ Supabase 表     │
                                          │ sys_role_button │
                                          │ _permissions    │
                                          └─────────────────┘
```

---

## 4. 实施任务分解

> 按依赖关系排序，标注负责人（按主理人团队成员分配）

### 阶段 0：基础设施（必须最先做）

| # | 任务 | 输出 | 负责 |
|---|------|------|------|
| 0.1 | 新建 `backend/core/permissions.py`：`PERM_REGISTRY` 常量、`@require_perm("...")` 装饰器（同步+异步双版本）、`require_perm_or_403` 工具 | `core/permissions.py` | Archi |
| 0.2 | 启动时自动同步权限表：`scripts/sync_perm_registry.py` — 扫所有 `__router_meta__` 控制器，提取 `method+path` → 生成 `domain:resource:action`，**upsert** 进 `iam/permissions` 表 | `scripts/sync_perm_registry.py` | Rex + Archi |
| 0.3 | Alembic 迁移：确保 `iam/permissions` 表已存在（Supabase 侧用 SQL 脚本，存 `deliverables/perm_migration.sql`） | `perm_migration.sql` | Rex |

### 阶段 1：后端按钮鉴权接入（按风险分层）

| # | 任务 | 接口数 | 优先级 | 负责 |
|---|------|--------|--------|------|
| 1.1 | **IAM 域**（最敏感，先做） | 16 | P0 | Archi |
| 1.2 | **trading/orders**（资金相关） | 1 | P0 | Archi |
| 1.3 | **strategies / backtest** | 10 | P1 | Archi |
| 1.4 | **datacenter / scheduler / inventory** | 25 | P1 | Archi |
| 1.5 | **market-data / macro-analysis / futures-discount** | 11 | P1 | Archi |
| 1.6 | **crawler**（含 cattle_global / mooket / wechat 子域） | 35+ | P2 | Archi |
| 1.7 | **crm / business / article / llm / ollama / code-gen** | 60+ | P3 | Archi |

**接入手法**：在每个写接口前加 `@require_perm("domain:resource:action")`，**不**改函数签名，不动业务逻辑。

### 阶段 2：自动扫描与强制（新接口保护）

| # | 任务 | 说明 | 负责 |
|---|------|------|------|
| 2.1 | `scripts/perm_lint.py` 扫描器：扫 `backend/src/apps/**/api/controllers.py`，**所有 POST/PUT/DELETE/PATCH 必须**带 `@require_perm(...)`，缺失则 exit 1 | 开发态 CI 钩子 | Tessa |
| 2.2 | GitHub Actions：`.github/workflows/perm_lint.yml`，PR 时跑 perm_lint，**无装饰器直接拒绝合并** | CI 闸门 | Rex |
| 2.3 | 前端 lint：`scripts/frontend_perm_sync.ts` — 扫所有 `v-auth="'...'"` 和 `<AuthButton perm="...">`，自动写入 `BUTTON_PERMISSION_CONFIG` 并打印 diff | 配合后端 | Tessa |

### 阶段 3：前端 UI 完善

| # | 任务 | 文件 | 负责 |
|---|------|------|------|
| 3.1 | 菜单权限对话框改造：父子联动 + 半选状态 + 显示按钮数量徽标 | `modules/role-permission-dialog.vue` | Tessa + Docu |
| 3.2 | 按钮权限对话框改造：左侧菜单树 / 右侧该菜单下按钮清单 / 全部加载自后端 `GET /iam/permissions/list?menu_id=...` | `modules/role-button-permission-dialog.vue` | Tessa |
| 3.3 | 新增「分配用户」对话框：角色列表行新增"分配用户"按钮，弹窗展示全量用户、搜索、按角色预选、回写 `app_users.roles` 数组 | `modules/role-assign-users-dialog.vue` + `role/index.vue` 加列 | Tessa + Docu |
| 3.4 | 封装 `<AuthButton perm="...">` 通用组件，替代散落的 `v-auth` 写法 | `src/components/AuthButton.vue` | Tessa |
| 3.5 | 用户登录后从 `GET /iam/permissions/list?user_id=me` 拉权限列表，存 `userStore.buttonPermissions` | `src/stores/modules/user.ts` | Tessa |

### 阶段 4：联调与回归

| # | 任务 | 负责 |
|---|------|------|
| 4.1 | 端到端：登录普通用户 → 访问各菜单 → 看不到无权限按钮 → 直接调 API 403 | Rex |
| 4.2 | 端到端：超级管理员绕过所有按钮鉴权 | Rex |
| 4.3 | 回归：现有 6327 个 pytest 不能挂 | Tessa |
| 4.4 | 新增测试：每个 require_perm 装饰器至少 1 个正向 + 1 个反向用例 | Tessa |
| 4.5 | 文档：更新 `docs/PERMISSIONS.md`（架构、装饰器用法、新接口接入 SOP） | Docu |
| 4.6 | 文档：操作手册《角色管理使用指南》（截图级别，分配菜单/按钮/用户三步走） | Docu |

---

## 5. 关键设计决策（ADR）

### ADR-1：权限数据落在 Supabase 沿用现状
- 理由：前端已大量直连 Supabase，迁移成本 2-3 倍于本期
- 代价：后端鉴权需 RPC 一次查 sys_role_button_permissions（已建索引，< 5ms）
- 备选：迁到 backend/data/iam.db（拒绝，本次不做）

### ADR-2：后端鉴权强制走 Supabase RPC（不是 SQLite 仓储）
- 复用 `backend/src/apps/iam/infrastructure/repositories.py` 的 DDD 实体精神，但 **底层数据源改用 Supabase 客户端**（`backend/core/supabase_client.py` 已存在）
- 包装出 `RoleRepository.list_button_perms(role_code: str) -> list[str]`
- 第一次查询走 Redis 缓存（5 分钟 TTL），缓存键 `perm:{role_code}`

### ADR-3：装饰器同步 + 异步双版本
- `@require_perm`（同步）和 `@require_perm_async`（async def）共存
- 优先用 async 版本，FastAPI 路由 95% 是 async

### ADR-4：自动 lint 强制新接口
- **不**在装饰器里加「未声明权限默认拒绝」，避免一次引入太多 403
- 而是用 **CI 闸门** 卡新增，存量分阶段补齐

### ADR-5：超级管理员绕过
- `role_code in {"r_super", "super_admin", "service_role"}` 直接放行
- 复用 `get_current_super_user` 已有的判断

### ADR-6：按钮 key 命名规范
- 格式：`<domain>:<resource>:<action>`
- domain 来自 `__router_meta__["domain"]`
- resource 来自路径第三段（去掉变量）
- action = `add` / `edit` / `delete` / `<verb>`（如 `publish` / `activate` / `run`）
- 例：`POST /api/v1/iam/roles/{role_id}/permissions` → `system:role:assign_perm`

---

## 6. 风险与缓解

| # | 风险 | 等级 | 缓解 |
|---|------|------|------|
| R1 | 存量 165 个写接口全量加装饰器引入大面积回归 | 🔴 | 分 7 批按阶段 1.1-1.7 滚动接入；每批跑 pytest + 手动烟测 |
| R2 | Supabase RPC 调用引入额外延迟 | 🟠 | 5 分钟 Redis 缓存 + 启动预热；监控 P99 < 50ms |
| R3 | 旧角色数据无 button_key 关联 | 🟠 | `sync_perm_registry.py` 一次性为所有现存角色补「默认管理员权限集」 |
| R4 | 前端 v-auth 与后端鉴权不一致 → 突然 403 | 🟡 | 先在测试环境开启 1 周观察日志；灰度切流 |
| R5 | perm_lint 误报（框架代码也算写接口） | 🟡 | 支持白名单 `# perm-lint: skip` 注释；框架文件默认豁免 |
| R6 | 字段权限（field_perm）本次不做 → 仍有数据越权风险 | 🟢 | 在文档中标注 P2 待办，下个迭代再补 |

---

## 7. 回滚方案

- **后端**：装饰器一行删，路由恢复只校验登录；上一版本代码 Git revert
- **前端**：`<AuthButton>` 退回 `v-auth` 即可，props 兼容
- **数据**：本方案不修改 Supabase 现有表结构，仅向 `iam/permissions` 表新增行；删除新增行即回滚
- **CI**：临时关掉 `perm_lint.yml` workflow

---

## 8. 验收清单（DoD）

- [ ] 所有 165 个写接口 **100% 接入** `@require_perm`（按阶段 1.x 滚动）
- [ ] `python scripts/perm_lint.py` 在 main 分支 **0 报错**
- [ ] PR 触发 `.github/workflows/perm_lint.yml` **失败阻断合并**
- [ ] 普通用户登录后，无权限的按钮 **不显示**（前端 v-auth / AuthButton）
- [ ] 普通用户直接 `curl` 调无权限接口，**返回 403**（后端兜底）
- [ ] 超管 `r_super` 跳过所有按钮鉴权
- [ ] pytest 6327 个用例 **全部通过**
- [ ] vitest 1095 个用例 **全部通过**
- [ ] `docs/PERMISSIONS.md` + `docs/ROLE_MANAGEMENT_USER_GUIDE.md` 文档上线
- [ ] 联调报告（阶段 4.1-4.2）有截图佐证

---

## 9. 实施顺序与时间估算

> 「人天」按一人 8 小时计，含联调、测试、文档。

| 阶段 | 任务数 | 估算 | 累计 |
|------|--------|------|------|
| 0 基础设施 | 3 | 1.5 | 1.5 |
| 1 后端接入（滚动 7 批） | 7 批 | 4 | 5.5 |
| 2 自动扫描 | 3 | 1.5 | 7.0 |
| 3 前端 UI | 5 | 4 | 11.0 |
| 4 联调文档 | 6 | 2 | 13.0 |

**总估算：13 人天（约 2.5 周单人，或 1 周 5 人并行）**

建议执行顺序：0 → 1.1 → 4.1 → 1.2-1.7 并行 → 2 → 3 → 4。

---

## 10. 待你确认的 4 个点

| # | 决策点 | 我的建议 | 你的选择 |
|---|--------|----------|---------|
| Q1 | 第一批只做 P0（IAM + trading）还是全量 165 个一次性铺？ | **滚动接入**（P0→P3） | ? |
| Q2 | 装饰器对所有现存写接口默认 403，还是给「默认放行 + 显式 403」？ | **默认放行**，靠 lint 强制新增 | ? |
| Q3 | 缓存层是否引入 Redis？目前项目有没有现成的？ | **是**（已有 `core/cache.py` 的话） | ? |
| Q4 | 「分配用户」是否同时支持「按用户批量分配角色」双向？ | **只做角色→用户**单向 | ? |

---

> 本方案由工程保障团队编排（Zhen / Archi / Rex / Tessa / Docu），等待你拍板后进入实施。
