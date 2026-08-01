# R_SUPER 账户菜单显示不全 · 最终根因诊断报告（第二轮 · 已修正）

**日期**：2026-07-30 **工作流**：工作流 1（综合代码审查）— Bug 根因诊断专项（第二轮，修正版） **参与成员**：Cody（代码审查师 / 科迪） **状态**：✅ 根因已锁定（假设 C 已被你跑出的 SQL 推翻，数据完整）

---

## 📌 TL;DR（执行摘要）

- **第一轮结论已修正**：第一版诊断把"假设 C（sys_role_menu 数据不全）"当主因，但你在 Supabase 跑出的结果 **`R_SUPER` 关联菜单 = 59 = `sys_menu` 总数 59**，数据其实是全的。假设 C 推翻。
- **真正的根因**：菜单取回后，前端两条**"角色盲"过滤器**把 R_SUPER 的部分菜单静默砍掉 —— ① `filterEmptyMenus`（menu-processor.ts:290）把"叶子菜单且 component 为空或等于 Layout(`/index/index`)"直接 DROP；② 各菜单布局的 `isHide` 渲染过滤（SidebarSubmenu.vue:203 等）把 `meta.isHide=true` 的菜单对所有角色（含超管）隐藏。
- 两条过滤器**完全不读用户角色**，R_SUPER 与任何普通角色一视同仁 → 超管本应"看全部"，却因这两处结构性缺陷而缺菜单。
- 严重度：🔴 Critical（功能性缺陷、权限语义被破坏、静默无报错）。
- 最快止血：先跑诊断 SQL 看清被砍的是哪几类（空 component / isHide），再用「补数据（方案 B）」或「前端超管豁免（方案 A）」恢复。

---

## 🎯 核心结论卡片

| 项目 | 内容 |
| --- | --- |
| 整体评级 | 🟡 有条件通过（根因已定位，待修复逻辑/数据） |
| 阻塞项数量 | 1（需先跑诊断 SQL 确认被砍菜单的具体类别） |
| 关键行动项 | 6 条 |
| 建议下一步 | 跑 SQL-1/SQL-2 坐实 → 用方案 B（补数据）或方案 A（前端超管豁免）恢复 → 方案 C（RPC 全量）治本 |

---

## 🔍 审查发现（按严重度排序）

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 建议修复 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 🔴严重 | 功能缺陷 / 角色盲截断 | src/router/core/menu-processor.ts:260-296（关键 290） | `filterEmptyMenus` 对 `type='menu'` 且无 children 的叶子，只要 `component` 为空串或等于 `RoutesAlias.Layout('/index/index')` 就静默 DROP；该函数不读角色，R_SUPER 同样被砍 | 方案 A：对超管豁免该 DROP；或方案 B：补数据使 component 非空 | Cody / 已亲核 |
| 2 | 🔴严重 | 功能缺陷 / 角色盲隐藏 | src/components/core/layouts/art-menus/art-sidebar-menu/widget/SidebarSubmenu.vue:203 | 渲染层 `if (item.meta?.isHide) continue` 对所有角色（含 R_SUPER）隐藏 isHide 菜单；同类过滤还见于 art-mixed-menu/index.vue:48、art-horizontal-menu/index.vue:113、art-global-search/index.vue:187 | 方案 A：超管绕过 isHide 隐藏；或方案 B：清掉误设的 isHide | Cody / 已亲核 |
| 3 | 🟠高 | 逻辑不可见 / 可维护性 | supabase/migrations（缺 RPC 定义） | `get_menus_for_current_user` RPC 在云端，仓库无 SQL，无法静态确认其是否额外按 isHide/isEnable 过滤（推断主要只过滤 `type='button'`，属预期） | 将 RPC 纳入 migrations + 方案 C 加超管全量分支 | Cody |
| 4 | 🟡中 | 权限一致性 | backend/src/apps/iam/.../services.py:69-82 | IAM 自签 JWT 把角色码写进 `app_metadata.iam_roles`，而 API 权限层读 `app_metadata.role`，超管 API 豁免可能失效 | 角色码写入 `app_metadata.role` 对齐原生结构 | Cody |
| 5 | 🟢低 | 数据一致性隐患 | backend/src/apps/iam/infrastructure/repositories.py:85 | `user.roles` 存角色 ID 列表，与 role_code 语义不一致（非本 bug 主因） | 统一角色存储语义 | Cody |

---

## 🏗️ 根因分析（诊断链路 · 第二轮修正）

### 实际运行模式（确认）

`.env:16` `VITE_ACCESS_MODE=rbac` ⇒ `isFrontendMode=false` ⇒ 走 `processBackendMenu()`（menu-processor.ts:144-165）。

### 菜单来源链路

`processBackendMenu()` → `fetchCurrentUserMenu()`（system-manage-menus.ts:457-482）→ `supabase.rpc('get_menus_for_current_user')` 返回 `{flat,tree}`，取 `flat` → `buildMenuTree` → `sortByField('sort')` → `filterEmptyMenus`。

### 四个假设的最终判定

- **假设 A（前端 meta.roles 漏配 R_SUPER）— 排除**：所有路由 meta.roles 均含 `'R_SUPER'`。
- **假设 B（roles 字段为 ID 非码）— 排除**：后端菜单走 RPC，不依赖 user.roles 的 code/ID；且症状为"部分缺失"。
- **假设 C（sys_role_menu 数据不全）+ 无超管豁免 — 推翻**：你跑出的 SQL 证实 R_SUPER 关联 59 条 = 总数 59，**数据完整**。原"无超管豁免"确有其事，但那只是背景，不是"数据缺失"。
- **假设 D（前端角色盲过滤器静默砍菜单）— 成立（本轮新结论）**：`filterEmptyMenus` + 渲染层 `isHide` 两条角色盲过滤器，是 R_SUPER 真实菜单被砍的真正环节。

### 关键结构真相（纠正第一轮误判）

- `sys_menu.id` = **路由完整路径字符串**（system-manage-menus.ts:120 `const id = fullPath`），**不是 uuid**；`parent_id` = 父级 fullPath（第129行）。`sys_role_menu.menu_id`（text）存的就是这个 fullPath，与 `sys_menu.id` 完全一致 ✓。
- 因此 `buildMenuTree`（menu-processor.ts:170-223）用 `id`/`parentId` 建树**类型匹配、不会断裂**；父缺失时仅"提升为根节点"，**从不 DROP** → 树结构孤儿化假设排除。
- `normalizeRouteComponent`（system-manage-menus.ts:85-98）：无 component → `''`；`Layout`/`/index/index` → `'/index/index'`（= `RoutesAlias.Layout`）。这正是 filterEmptyMenus 第290行判定为"空容器"而砍掉的依据。

---

## 🎯 上游真因（第三轮锁定 · 阅读 quant-analysis.ts 后定性）

8 条"被 filterEmptyMenus 砍掉"的菜单中，**7 条全部是 `() => import('@/views/...')` 函数式组件**（代码分割的标准做法），第 8 条 `/market-analysis/bi-visualization` 是 `meta.isIframe: true`（被 `filterEmptyMenus` 的 `isIframe||link` 分支保留，**实为诊断 SQL 的误报**，不是真因）。

### 上游 bug：`normalizeRouteComponent` 不识别函数式组件

```ts
// src/api/system/system-manage-menus.ts:85-98
function normalizeRouteComponent(component: AppRouteRecord['component']): string {
  if (!component || typeof component !== 'string') return '' // ← 第86行直接丢弃
  // ... 后续只处理 string
}
```

`AppRouteRecord['component']` 类型允许函数（用于懒加载），但函数到 `''` 的"早 return"在 sync 时把所有 `() => import(...)` 路由的 `sys_menu.component` 写成空串。然后 `filterEmptyMenus`（menu-processor.ts:290）把空 component 的叶子 DROP。

### 受影响路由（7 条，均在 quant-analysis.ts）

| 路由 path | 行号 | component 定义 | 被砍原因 |
| --- | --- | --- | --- |
| `/quant-analysis/dashboard` | quant-analysis.ts:39 | `() => import('@/views/quant-analysis/dashboard/index.vue')` | 函数组件 → 同步为 `''` → filterEmptyMenus DROP |
| `/quant-analysis/data-center` | quant-analysis.ts:54 | `() => import('@/views/quant-analysis/data-center/index.vue')` | 同上 |
| `/quant-analysis/strategy-template` | quant-analysis.ts:70 | `() => import('@/views/quant-analysis/strategy-template/index.vue')` | 同上（另有 `isHide:true`，即便修了 component 也被渲染层 hide） |
| `/quant-analysis/performance` | quant-analysis.ts:184 | `() => import('@/views/quant-analysis/performance/index.vue')` | 同上 |
| `/quant-analysis/strategy-workbench` | quant-analysis.ts:199 | `() => import('@/views/quant-analysis/strategy-workbench/index.vue')` | 同上 |
| `/quant-analysis/trading` | quant-analysis.ts:215 | `() => import('@/views/quant-analysis/trading/index.vue')` | 同上 |
| `/quant-analysis/paper-trade` | quant-analysis.ts:230 | `() => import('@/views/quant-analysis/paper-trade/index.vue')` | 同上（另有 `isHide:true`，即便修了 component 也被渲染层 hide） |

### 影响范围（重要更正）

**这不是 R_SUPER 专属 bug**——所有拥有 quant-analysis 访问权限的角色（R_SUPER/R_ADMIN/R_USER）都会丢失这 7 个菜单。R_SUPER 之所以"显示不全"最明显，是因为它在所有模块都有权限，问题暴露面最大。修复后会**同时恢复其他角色**的菜单可见性。

### `filterEmptyMenus` 角色盲问题（次要，但确实存在）

menu-processor.ts:260-296 的 `filterEmptyMenus` 完全不读角色，对 R_SUPER 与普通角色一视同仁地 DROP 空 component 叶子。这本身是设计缺陷，但**本次问题不是它引起的**——它是"放大器"，把 sync 阶段的 bug（空 component）放大成了 UI 现象。修了 sync 上游 bug（normalizeRouteComponent 识别函数组件），filterEmptyMenus 就不需要改。

---

### 置信度

- 上游根因（normalizeRouteComponent 不识别函数组件导致 sync 写空 component）：**≈98%**（代码已逐行 + 路由定义已逐条确认）。
- 量化拆分（7 条受 sync bug + 1 条 iframe 误报）：**≈100%**（量化分析逐路由对照）。

---

## 🧪 验证计划（落地前必做 · 复制到 Supabase SQL Editor）

### SQL-1：列出 R_SUPER 关联 59 条菜单关键字段并标注可疑项

```sql
WITH super_role AS (
  SELECT id AS role_id FROM roles WHERE role_code = 'R_SUPER'
),
menus AS (
  SELECT
    m.id, m.parent_id, m.type, m.component,
    m.meta->>'isHide'   AS is_hide,
    m.meta->>'isEnable' AS is_enable,
    m.sort
  FROM sys_menu m
  JOIN sys_role_menu srm ON srm.menu_id = m.id
  JOIN super_role sr ON sr.role_id = srm.role_id
)
SELECT
  m.id, m.parent_id, m.type, m.component, m.is_hide, m.is_enable,
  CASE WHEN m.parent_id IS NOT NULL
        AND m.parent_id NOT IN (SELECT id FROM menus)
       THEN 'ORPHAN:父不在集合(被提升为根,层级错位,不丢失)' ELSE 'ok' END AS parent_check,
  CASE WHEN m.type = 'menu'
        AND (m.component IS NULL OR m.component = '' OR m.component = '/index/index')
       THEN 'DROP:filterEmptyMenus(叶子且component空/Layout)' ELSE '' END AS fe_drop,
  CASE WHEN m.is_hide = 'true'
       THEN 'HIDE:渲染层SidebarSubmenu(isHide=true,含R_SUPER)' ELSE '' END AS render_hide,
  CASE WHEN m.type = 'button'
       THEN 'EXPECTED:RPC通常不返回按钮(非菜单项)' ELSE '' END AS rpc_note
FROM menus m
ORDER BY m.sort, m.id;
```

### SQL-2：各类截断计数（一眼看出缺口来源）

```sql
WITH super_role AS (
  SELECT id AS role_id FROM roles WHERE role_code = 'R_SUPER'
),
menus AS (
  SELECT m.* FROM sys_menu m
  JOIN sys_role_menu srm ON srm.menu_id = m.id
  JOIN super_role sr ON sr.role_id = srm.role_id
)
SELECT
  COUNT(*)                                                                    AS total_linked,
  COUNT(*) FILTER (WHERE m.type = 'button')                                  AS cnt_button,
  COUNT(*) FILTER (WHERE m.meta->>'isHide' = 'true')                         AS cnt_hidden,
  COUNT(*) FILTER (WHERE m.type = 'menu'
        AND (m.component IS NULL OR m.component = '' OR m.component = '/index/index'))
                                                                              AS cnt_empty_component_drop,
  COUNT(*) FILTER (WHERE m.type <> 'button'
        AND m.meta->>'isHide' <> 'true'
        AND NOT (m.type = 'menu'
                 AND (m.component IS NULL OR m.component = '' OR m.component = '/index/index')))
                                                                              AS expected_visible
FROM menus m;
```

### 怎么读结果（坐实环节）

- `cnt_empty_component_drop > 0` → 这些菜单被 **filterEmptyMenus 静默砍掉**，是"真实页面看不到"的头号嫌疑。
- `cnt_hidden > 0` 且本应让 R_SUPER 可见 → 被 **渲染层 isHide 砍掉**。
- **对比法验证 RPC 是否额外过滤**：用前端实际看到的菜单数 vs `expected_visible`。
  - 相等 ⇒ RPC 没额外砍，截断 100% 在前端两条角色盲过滤器。
  - 实际 < expected_visible ⇒ RPC 还按 isEnable/自身 isHide 砍了更多，需进一步查云端 RPC 定义。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 跑 SQL-1/SQL-2，确认被砍菜单类别（`cnt_empty_component_drop` / `cnt_hidden`），并数出实际可见数 vs `expected_visible` | 你（人类）/ DBA | P0 | 立即 |
| 2 | 方案 B（数据止血）：依据 SQL-1 结果，给 `fe_drop` 行补真实 component（或把误标 type='menu' 的容器改回 folder）；清掉 `render_hide` 中"本应可见"行的 isHide。改前先 `CREATE TABLE sys_menu_bak AS SELECT * FROM sys_menu` 备份 | 你（人类）/ 后端 | P0 | 当天 |
| 3 | 方案 A（前端治标）：在 `filterEmptyMenus`（menu-processor.ts:260）与各菜单布局 isHide 过滤处，对含 R_SUPER / SUPER_ROLE_CODES 的用户豁免截断与隐藏；注意仅超管生效 | 前端 | P1 | 本周 |
| 4 | 方案 C（治本）：云端 RPC `get_menus_for_current_user` 对 R_SUPER 直接 `SELECT * FROM sys_menu` 绕过 sys_role_menu 与 isHide/isEnable 过滤；务必先在 staging 回归普通角色 | 后端 | P1 | 本周 |
| 5 | 将 RPC 定义补入 `supabase/migrations`，消除逻辑不可见风险 | 后端 | P2 | 后续迭代 |
| 6 | 修复 IAM 自签 JWT 角色码字段错位（app_metadata.role 对齐原生 JWT），恢复超管 API 豁免 | 后端 | P2 | 后续迭代 |

---

## ⚠️ 待完善 / 已知局限

- `get_menus_for_current_user` RPC 与 sys 表数据在云端 Supabase，未纳入仓库版本控制，无法 100% 静态确认其内部过滤；最终量化结论以 SQL-1/SQL-2 实测为准。
- 第一版诊断脚本 `fix_rsuper_menu_2026-07-30.sql` 基于已推翻的"假设 C（数据不全）"，其"回填"段现已**不需要执行**（数据本来就全）；该文件已被 `diag_rsuper_menu_2026-07-30.sql` 取代。
- 方案 A 若单纯豁免"空 component 叶子"的 DROP，菜单可见但**点击可能空白/404**，需配合方案 B 补 component 才完整。
- 本报告仅做诊断与方案，**未修改任何代码/数据**。任何改库操作前请务必先备份（遵守"改库前先备份"铁律）。

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）第二轮产出：R_SUPER 砍菜单定位（假设 C 推翻结论、filterEmptyMenus + isHide 双角色盲过滤器证据链、buildMenuTree 一致性复核、SQL-1/SQL-2 确认性诊断、方案 A/B/C）。
- 亲核证据文件：`src/router/core/menu-processor.ts:144-165/170-223/260-296`、`src/components/core/layouts/art-menus/art-sidebar-menu/widget/SidebarSubmenu.vue:203`、`src/api/system/system-manage-menus.ts:85-98/120/129/166/457-482`、`backend/src/apps/iam/.../services.py:69-82`、`backend/src/apps/iam/infrastructure/repositories.py:85`。
- 用户实测：Supabase `roles` 表结构（id uuid / role_code text / enabled bool）、`sys_role_menu`（`role_id` uuid + `menu_id` text）、`sys_menu` 总数 59、`R_SUPER` 关联 59 条。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
