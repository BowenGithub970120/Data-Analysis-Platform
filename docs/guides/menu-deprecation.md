# 菜单废弃/下线流程规范

> **适用版本**：v3.0.1+ **最后更新**：2026-07-26 **目标读者**：前端开发者、技术负责人、项目经理

---

## 概述

菜单废弃不是"删掉路由就完事"。直接删除会导致用户书签失效、外部链接 404、权限码残留等问题。本文档定义了标准的三阶段废弃流程，确保平滑过渡。

---

## 三阶段废弃流程

```
阶段 1：标记废弃         阶段 2：软删除           阶段 3：硬删除
（1 个版本周期）         （1 个版本周期）         （1 个版本后）

isHide: true           redirect 到替代页面       删除路由/视图/i18n/权限
@deprecated 注释        URL 自动跳转              清理所有引用
菜单隐藏，URL 可访问    用户无感知跳转             彻底下线
```

### 阶段 1：标记废弃

**时间**：1 个版本周期（如 v3.1.0）

**目标**：告知用户该页面即将废弃，但不影响现有功能。

**操作步骤**：

1. **隐藏菜单入口**：在路由 meta 中设置 `isHide: true`

   ```typescript
   // src/router/modules/old-module.ts
   {
     path: 'old-report',
     name: 'OldReport',
     component: '/old-module/old-report/index',
     meta: {
       title: 'menus.oldModule.oldReport',
       isHide: true,            // ← 菜单中不显示，但 URL 仍可访问
       keepAlive: false,
       roles: ['R_SUPER', 'R_ADMIN'],
       authMark: 'old-module:old-report'
     }
   }
   ```

2. **添加 `@deprecated` JSDoc 注释**：

   ```typescript
   /**
    * 旧版报表路由
    *
    * @deprecated 自 v3.1.0 起废弃，请使用新版利润分析（/business-analysis/profit）
    * @see {@link ./business-analysis.ts} — 替代路由
    * @removal v3.3.0 — 计划硬删除
    */
   export const oldReportRoutes: AppRouteRecord = {
     // ...
   }
   ```

3. **在页面组件顶部添加废弃提示**（可选但推荐）：

   ```vue
   <!-- src/views/old-module/old-report/index.vue -->
   <template>
     <div class="glass-card" style="padding: 16px">
       <el-alert
         type="warning"
         title="此页面已废弃"
         description="该报表将在 v3.3.0 版本下线，请使用新版利润分析。"
         show-icon
         closable
         style="margin-bottom: 16px"
       />
       <!-- 原有内容 -->
     </div>
   </template>
   ```

4. **更新变更记录**：在 `docs/changelog/menu-changelog.md` 中记录。

**阶段 1 检查清单**：

- [ ] `isHide: true` 已设置
- [ ] `@deprecated` JSDoc 注释已添加（注明替代方案和计划删除版本）
- [ ] 页面组件添加了废弃提示（可选）
- [ ] 变更记录已更新

---

### 阶段 2：软删除

**时间**：1 个版本周期（如 v3.2.0）

**目标**：自动将旧 URL 访问重定向到替代页面。

**操作步骤**：

1. **添加 redirect 配置**：

   ```typescript
   // src/router/modules/old-module.ts
   {
     path: 'old-report',
     name: 'OldReport',
     redirect: '/business-analysis/profit',   // ← 自动跳转到替代页面
     meta: {
       title: 'menus.oldModule.oldReport',
       isHide: true,
       keepAlive: false,
       roles: ['R_SUPER', 'R_ADMIN'],
       authMark: 'old-module:old-report'
     }
   }
   ```

   > **注意**：此阶段保留 `component` 是可选的。如果不需要用户访问原页面，可直接移除 `component`，仅保留 `redirect`。

2. **如需保留原页面访问**（用于对比/过渡）：

   ```typescript
   {
     path: 'old-report',
     name: 'OldReport',
     component: '/old-module/old-report/index',   // 仍可访问原页面
     redirect: '/business-analysis/profit',        // 但默认跳转
     meta: { /* ... */ }
   }
   ```

   此时用户访问 `/old-module/old-report` 会自动跳转，但可以通过其他方式（如去掉 redirect 的临时调试）访问原页面。

3. **更新 `@deprecated` 注释**：将 `@removal` 版本更新为下一个版本。

**阶段 2 检查清单**：

- [ ] `redirect` 已配置到替代页面
- [ ] `@deprecated` 注释的 `@removal` 版本已更新
- [ ] 验证：访问旧 URL 自动跳转到替代页面
- [ ] 变更记录已更新

---

### 阶段 3：硬删除

**时间**：阶段 2 完成后 1 个版本周期（如 v3.3.0）

**目标**：彻底删除所有相关代码和配置。

**操作步骤**：

1. **删除路由定义**：从 `src/router/modules/` 中移除对应的路由模块文件（或从文件中移除对应路由条目）
2. **从 `index.ts` 中移除注册**：在 `src/router/modules/index.ts` 中移除 import 和 `routeModules` 数组中的条目
3. **删除视图组件**：删除 `src/views/` 下的对应目录和文件
4. **清理 i18n**：从 `zh.json` 和 `en.json` 的 `menus` 对象中删除对应条目
5. **清理权限码**：通知后端删除对应的页面级和按钮级权限码
6. **全局搜索引用**：搜索以下模式，清理所有残留引用

   ```bash
   # 搜索残留引用
   grep -r "old-report" src/                    # 路由 path 引用
   grep -r "OldReport" src/                     # 路由 name 引用
   grep -r "old-module:old-report" src/         # authMark 引用
   grep -r "menus.oldModule.oldReport" src/     # i18n key 引用
   ```

7. **更新变更记录**：在 `docs/changelog/menu-changelog.md` 中记录为「下线」。

**阶段 3 检查清单**：

- [ ] 路由定义已删除
- [ ] `index.ts` 中的注册已移除
- [ ] 视图组件文件已删除
- [ ] `zh.json` 和 `en.json` 中的 i18n 条目已清理
- [ ] 已通知后端清理权限码
- [ ] 全局搜索无残留引用
- [ ] 变更记录已更新

---

## 下线检查清单（总览）

在进入阶段 3（硬删除）之前，必须完成以下全面检查：

### 引用检查

- [ ] **路由跳转引用**：搜索 `router.push('/old-path')` 和 `router.replace('/old-path')`

  ```bash
  grep -rn "router\.\(push\|replace\).*old-path" src/
  ```

- [ ] **`<router-link>` 引用**：搜索 `<router-link to="/old-path"`

  ```bash
  grep -rn "<router-link.*old-path" src/
  ```

- [ ] **导航菜单引用**：搜索硬编码的路径跳转

  ```bash
  grep -rn "old-path" src/ --include="*.ts" --include="*.vue" --include="*.js"
  ```

### 外部依赖检查

- [ ] **书签/外部链接**：检查 nginx 访问日志中是否仍有对旧路径的请求
- [ ] **文档引用**：检查项目文档（README、Wiki、帮助页面）中是否引用了旧路径
- [ ] **邮件/通知模板**：检查系统通知、邮件模板中是否包含旧 URL

### 权限检查

- [ ] **前端权限码**：确认 `authMark` 对应的权限码已在后端标记为废弃
- [ ] **后端 permission 表**：确认后端已移除或禁用相关权限记录
- [ ] **角色关联**：确认没有角色仍关联已删除的权限码

### i18n 检查

- [ ] **zh.json**：移除 `menus` 下的对应条目
- [ ] **en.json**：移除 `menus` 下的对应条目
- [ ] **其他语言文件**：如果项目支持更多语言，逐一检查

---

## 通知模板

### 团队通知（阶段 1 — 标记废弃）

```markdown
## [Menu 废弃通知] 「旧版利润报表」即将废弃

**废弃页面**：旧版利润报表（/business-analysis/old-profit） **替代页面**：新版利润分析（/business-analysis/profit） **废弃原因**：新版利润分析已上线，功能完全覆盖旧版，旧版数据不再更新

**时间线**：

- v3.1.0（本周）— 菜单中隐藏，URL 仍可访问
- v3.2.0（2 周后）— URL 自动跳转到新版
- v3.3.0（4 周后）— 彻底下线

**行动要求**：

- 请各业务方更新内部文档和书签，改用新版利润分析
- 如有依赖旧版 API 的脚本/工具，请在 4 周内完成迁移
- 如有疑问请联系 @zhangsan
```

### 团队通知（阶段 3 — 硬删除）

```markdown
## [Menu 下线通知] 「旧版利润报表」已彻底下线

**下线页面**：旧版利润报表（/business-analysis/old-profit） **下线版本**：v3.3.0 **替代页面**：新版利润分析（/business-analysis/profit）

**已清理内容**：

- 路由定义：`src/router/modules/old-report.ts`
- 视图组件：`src/views/old-module/old-report/`
- i18n 条目：`menus.oldModule.oldReport`
- 权限码：`old-module:old-report` 及其子权限

**如有遗漏**：如发现仍有页面或链接指向已下线的旧版页面，请联系 @zhangsan。
```

---

## 重定向策略

### redirect 配置方式

在 Vue Router 中，使用路由的 `redirect` 字段：

```typescript
// 方式 1：redirect 到路径字符串（推荐）
{
  path: 'old-report',
  redirect: '/business-analysis/profit'
}

// 方式 2：redirect 到命名路由
{
  path: 'old-report',
  redirect: { name: 'BusinessAnalysisProfit' }
}

// 方式 3：redirect 函数（带参数转发）
{
  path: 'old-report/:id',
  redirect: (to) => {
    return { path: '/business-analysis/profit', query: { from: 'old', refId: to.params.id } }
  }
}
```

### 301 vs 302 选择

| 场景 | 选择 | 原因 |
| --- | --- | --- |
| **前端 SPA 路由 redirect** | 使用 Vue Router `redirect`（前端 302 等价行为） | 前端路由跳转，浏览器 URL 会更新 |
| **nginx 层面重定向** | 使用 `301 Moved Permanently` | 告知搜索引擎和浏览器永久迁移，更新索引 |
| **临时迁移（阶段 2）** | 使用 `302 Found`（nginx） | 搜索引擎保留旧 URL，后续可能恢复 |

> **建议**：阶段 2 在 nginx 层配置 `302`，阶段 3 确认永久下线后改为 `301`。

### nginx 重定向配置示例

```nginx
# 阶段 2：临时重定向（302）
location /old-module/old-report {
    return 302 /business-analysis/profit;
}

# 阶段 3：永久重定向（301）
location /old-module/old-report {
    return 301 /business-analysis/profit;
}
```

---

## 变更记录关联

每次菜单废弃/下线操作都必须在 `docs/changelog/menu-changelog.md` 中记录。详见 [菜单变更记录规范](./menu-changelog.md)。

**关联条目示例**：

```markdown
## 2026-09-01 — 废弃旧版利润报表（阶段 1）

| 字段         | 内容                                                     |
| ------------ | -------------------------------------------------------- |
| **日期**     | 2026-09-01                                               |
| **模块**     | business-analysis                                        |
| **变更类型** | 废弃                                                     |
| **变更前**   | 旧版利润报表正常显示                                     |
| **变更后**   | 设置 isHide: true，菜单中不显示。添加 @deprecated 注释。 |
| **影响范围** | 路由 OldReport、侧边栏菜单                               |
| **回滚方案** | 将 isHide 改回 false，移除 @deprecated 注释              |
| **PR 链接**  | [#1678](https://github.com/xxx/pull/1678)                |
| **负责人**   | wangwu                                                   |

## 2026-10-15 — 旧版利润报表软删除（阶段 2）

| 字段         | 内容                                                     |
| ------------ | -------------------------------------------------------- |
| **日期**     | 2026-10-15                                               |
| **模块**     | business-analysis                                        |
| **变更类型** | 修改路径                                                 |
| **变更前**   | 旧版利润报表 isHide: true，URL 可访问                    |
| **变更后**   | 添加 redirect 到 /business-analysis/profit，URL 自动跳转 |
| **影响范围** | 路由 OldReport                                           |
| **回滚方案** | 移除 redirect 配置                                       |
| **PR 链接**  | [#1890](https://github.com/xxx/pull/1890)                |
| **负责人**   | wangwu                                                   |

## 2026-11-01 — 旧版利润报表硬删除（阶段 3）

| 字段 | 内容 |
| --- | --- |
| **日期** | 2026-11-01 |
| **模块** | business-analysis |
| **变更类型** | 下线 |
| **变更前** | 旧版利润报表 redirect 到新版 |
| **变更后** | 完全删除路由、视图、i18n、权限码 |
| **影响范围** | 路由 OldReport、视图 old-module/old-report/、i18n menus.oldModule.oldReport、权限码 old-module:old-report |
| **回滚方案** | 从 v3.2.0 标签恢复相关文件，重新注册路由 |
| **PR 链接** | [#2012](https://github.com/xxx/pull/2012) |
| **负责人** | wangwu |
```

---

## 常见问题

### Q: 废弃流程必须走三个阶段吗？能不能直接删除？

**A**: 取决于页面是否已被用户使用。

- **从未上线的页面**（开发中的功能）→ 可直接删除
- **已上线但确认无用户使用**（如内部工具，通过日志确认 0 访问）→ 可直接删除
- **已上线且有用户使用** → 必须走三阶段流程

### Q: 如果替代页面还没开发完，可以先废弃旧页面吗？

**A**: 不推荐。阶段 2 需要 `redirect` 到替代页面。建议：

1. 先开发替代页面并上线
2. 再启动旧页面的废弃流程

### Q: 旧页面在多个版本中一直处于阶段 1，怎么办？

**A**: 不要无限期停留在阶段 1。设定明确的硬删除截止日期，超过截止日期未收到反对意见则自动推进到下一阶段。
