# 前端工程审查报告

> 审查日期：2026-05-23
> 项目：Art Data Platform（Vue 3 + Pinia + Element Plus + Supabase + Vite）
> 范围：`src/` 目录下全部前端源码

---

## 0. 项目概览

| 指标 | 数值 |
|------|------|
| Vue 组件 | 285 个 |
| TypeScript 文件 | 398 个 |
| SCSS 文件 | 64 个 |
| Store 模块 | 25 个（23 文件 + 2 子目录） |
| API 模块 | 11 个目录，52 个文件 |
| Hooks | 22 个（含 15 个 core hooks） |
| View-level Composables | 70 个（分布在 12 个 view 目录） |
| 共享 Composables | 4 个 |
| 前端测试 | 11 个 |
| vue-tsc | 0 errors |
| i18n 采用率 | 80%（132/165 个 view 文件） |

---

## 1. 架构模式

### 1.1 目录结构 — 合理但有冗余层

```
src/
├── api/            ← 11 个业务模块（按领域划分）
├── assets/styles/  ← 15 个 SCSS partials + 设计令牌
├── composables/    ← 4 个共享 composable
├── components/     ← 119 个组件（含嵌套子目录）
├── config/         ← 按钮权限配置（34K，偏大）
├── hooks/          ← 22 个 hook（含 core/ 子目录）
├── locales/        ← i18n（zh + en）
├── router/         ← 25 个文件（含 guards）
├── store/          ← 25 个 Pinia 模块
├── types/          ← 类型定义（含 generated）
├── utils/          ← 工具函数
└── views/          ← 165 个 view（含 111 个子组件）
```

**优点**：清晰的模块边界，views 按 `业务域/功能/组件` 三级组织，路由与视图对应关系明确。

**问题**：`hooks/` 和 `composables/` 职责重叠——`hooks/core/` 含 15 个通用 hook（useTable、useChart、usePermission 等），而各 view 下也有 `composables/` 目录。两者本质上都是组合式函数，命名和组织方式不统一。

### 1.2 Router — 结构清晰

- 路由按业务模块拆分到 `router/modules/`
- `beforeEach` guard 处理认证和权限
- 全量使用 `() => import()` 懒加载
- `afterEach` 处理 loading 和标签页

**无需改动。**

### 1.3 Store — 需要整理

当前 25 个 store 模块分布：

```
src/store/
├── index.ts
├── modules/
│   ├── market-insight/    ← 子目录（2 文件）
│   ├── market-sktime/     ← 子目录（含 execution.ts 30K）
│   ├── beef-articles.ts
│   ├── beef-crawler.ts    ← 直接用 fetch()，绕过 authFetch
│   ├── quant-analysis.ts
│   ├── quant-backtest.ts
│   ├── quant-datasource.ts
│   ├── quant-factor.ts
│   ├── quant-shared.ts
│   ├── quant-strategy.ts
│   └── ...（13 个文件）
```

**问题**：
- `beef-crawler.ts` 直接使用 `fetch()` 而非 `authFetch/createApi`，缺少 JWT 注入和统一错误处理
- 部分大型 store（`market-sktime/execution.ts` 30K）需要拆分
- Store 模块没有统一的命名规范——有的用 kebab-case（`beef-crawler`），有的用 camelCase 隐含（`quantAnalysis`）

---

## 2. API 层

### 2.1 双模式并存

| 模式 | 采用数 | 说明 |
|------|--------|------|
| `createApi()` | 42 处（22 个文件） | 统一封装，自动 JWT、错误处理、data 提取 |
| `authFetch()` 直接调用 | 16 个文件 | 手动拼接 URL 和参数 |
| `fetch()` 直接调用 | 6+ 处 | 绕过认证，无统一错误处理 |

**问题**：
1. **16 个 authFetch-only 文件**未迁移到 `createApi`，每个文件都手动处理 URL 拼接和响应解析
2. **4 个文件混用两种模式**（`market-insight.ts`、`alerts.ts`、`backtrader.ts`、`quant-analysis.ts`），同一文件内既有 createApi 实例又有 authFetch 直接调用
3. **`beef-crawler.ts` store 直接用 `fetch()`**，完全绕过认证层

### 2.2 响应格式不统一

`createApi` 默认提取 `result.data`，但 `authFetch` 调用方需要各自处理 `data.data`、`data.gateways`、`data.list` 等不同格式。缺少统一的响应类型约束。

---

## 3. 类型安全

### 3.1 any 类型

| 位置 | 数量 |
|------|------|
| `.ts` 文件 | 126 处 |
| `.vue` 文件 | 50 处 |
| **合计** | **176 处** |

从 744 降至 176（↓76%），进展显著，但仍有优化空间。

### 3.2 @ts-ignore / @ts-expect-error

仅 3 处，非常克制。

### 3.3 类型定义

- `types/database.generated.ts`（30K）：Supabase 自动生成的数据库类型
- `types/import/components.d.ts`（35K）：unplugin 自动生成的组件类型
- 业务类型分散在各 API 文件中，缺少统一的类型导出入口

---

## 4. 组件质量

### 4.1 巨型组件

Top 10 最大的 Vue 文件：

| 文件 | 大小 | 问题 |
|------|------|------|
| `backtest-hub/index.vue` | 56K | 组合编排层，已有 composable 提取 |
| `profit-analysis/index.vue` | 45K | 主页，需要拆分 |
| `beef-console/CrawlerManager.vue` | 45K | 独立模块 |
| `customs-database/index.vue` | 43K | 独立模块 |
| `ReverseCalculationPanel.vue` | 43K | 子组件偏大 |
| `ProfitFormDialog.vue` | 42K | 表单对话框偏大 |
| `CrawlerPanel.vue` | 42K | 子组件偏大 |
| `ComprehensiveAnalysisChart.vue` | 41K | 图表组件偏大 |
| `FilterConfig.vue` | 35K | 配置面板偏大 |
| `server-monitor/index.vue` | 35K | 监控页面 |

**普遍问题**：40K+ 的组件即使有 composable 提取，template 和 style 本身也过长。建议对 40K+ 的组件做进一步的子组件拆分。

### 4.2 Composable 质量分布

| 目录 | 文件数 | 最大文件 |
|------|--------|---------|
| `profit-analysis/composables/` | 13 | — |
| `quant-analysis/strategy/composables/` | 9 | — |
| `quant-analysis/backtest-hub/composables/` | 6 | `useBacktestOptimizer.ts` 27K |
| `quant-analysis/factor/composables/` | 6 | — |
| `insight/composables/` | 5 | `useInsightCharts.ts` 32K |
| `data/composables/` | 5 | — |
| `charts/composables/` | 2 | `useChartData.ts` 40K |

**`useChartData.ts`（40K）和 `useInsightCharts.ts`（32K）** 是最大的 composable，承载了完整的图表生命周期管理。建议按图表类型拆分。

### 4.3 Vue 最佳实践

| 检查项 | 状态 |
|--------|------|
| 100% `<script setup>` | ✅ 165/165 |
| Options API 残留 | ✅ 0 处 |
| `defineProps/defineEmits` 使用 | ✅ 290 处 |
| `v-for` + `:key` | ⚠️ 约 143 处 v-for 无 `:key`（需排除 false positive） |

---

## 5. 样式系统

### 5.1 三套体系并存

| 体系 | 使用量 | 说明 |
|------|--------|------|
| Tailwind CSS | ~2000 处 class 引用 | 通过 `tailwindcss()` Vite 插件 + `@tailwind` 指令 |
| SCSS scoped | 109 个组件 | `<style lang="scss" scoped>` |
| Element Plus CSS 变量 | ~294 处 dark mode 相关 | `--el-*` CSS 变量 |

**问题**：
1. **Tailwind 和 SCSS 混用**：89 个组件同时使用 Tailwind class 和 scoped SCSS，缺乏明确的使用边界
2. **`:deep()` 滥用**：183 处 deep 选择器，大量用于覆盖 Element Plus 默认样式。建议将通用覆盖提取到全局样式
3. **设计令牌不统一**：SCSS 变量用 `$art-primary`（OKLCH），Tailwind 用 CSS 变量 `--color-primary`，Element Plus 用 `--el-color-primary`。三套颜色体系需要同步

### 5.2 设计令牌

`src/assets/styles/core/variables.scss` 定义了完整的设计令牌体系：
- OKLCH 颜色系统（primary/success/warning/error）
- 灰阶系统
- 间距/圆角/阴影

**建议**：将设计令牌统一为 CSS 变量，让 Tailwind 和 SCSS 都引用同一套变量，消除重复定义。

### 5.3 暗色模式

294 处 dark mode 相关代码。有独立的 `dark.scss` 和 `el-dark.scss`。实现较完整。

---

## 6. 状态管理

### 6.1 Store 使用模式

| 模式 | 使用量 |
|------|--------|
| `storeToRefs()` | 56 处 |
| `toRef(store, 'xxx')` | 33 处 |
| 直接访问 `store.xxx` | 大量（Pinia 默认支持响应性） |

**无一致性问题**。`storeToRefs()` 和 `toRef()` 都能保持响应性，项目规范倾向 `toRef()` 单字段解构。

### 6.2 Store 初始化

部分 store 在 `onMounted` 中异步加载数据，部分在 router guard 中预加载。缺少统一的初始化策略。

---

## 7. 工程化

### 7.1 工具链

| 工具 | 状态 | 备注 |
|------|------|------|
| Vite | ✅ | 含 vue() + vueJsx() + tailwindcss() + AutoImport + Components |
| TypeScript | ✅ | vue-tsc 0 errors, noImplicitAny + strictNullChecks |
| vue-tsc | ✅ | 0 errors |
| ESLint | ❌ | 无配置文件 |
| Prettier | ✅ | 有配置 |
| Stylelint | ✅ | 有配置 |
| Vitest | ✅ | 有配置，122 passed |
| PostCSS | ✅ | 含 charset-removal 插件 |

**关键缺失：ESLint**。没有 ESLint 意味着：
- 无代码风格自动检查
- 无未使用变量/导入检测
- 无 Vue 模板最佳实践规则（如 `v-for` 必须有 `:key`）

### 7.2 自动导入

通过 `unplugin-auto-import` + `unplugin-vue-components` 实现：
- Vue API（ref, computed, watch 等）自动导入
- Element Plus 组件按需导入
- 自定义组件自动注册

**已记录禁止 `await import('element-plus')` 动态导入**（会导致 unplugin-element-plus 注入的静态 import 语法错误）。

### 7.3 环境变量

15 个 `VITE_*` 环境变量，3 个 `.env` 文件（已合并优化）。命名清晰。

---

## 8. 性能相关

### 8.1 路由懒加载

✅ 全部路由使用动态 `import()` 加载。

### 8.2 代码分割

未发现手动 `defineAsyncComponent` 使用。大型组件（40K+）没有做拆分，可能影响首屏。

### 8.3 console 语句

**310 处** `console.log/warn/error/debug`。生产构建中应该被 tree-shake 或通过 Vite 插件移除。

### 8.4 localStorage 使用

66 处 localStorage/sessionStorage 访问。缺少统一的存储抽象层。

---

## 9. 优化建议优先级

### P0 — 应尽快修复

| # | 问题 | 影响 | 建议 |
|---|------|------|------|
| 1 | **无 ESLint 配置** | 无法自动检测代码问题，v-for 无 :key 等 | 引入 `@vue/eslint-config-typescript` + `eslint-plugin-vue`，配置推荐的 Vue 3 规则 |
| 2 | **API 层 authFetch-only 文件未统一** | 16 个文件手动处理认证和错误，维护成本高 | 逐步迁移到 `createApi`，统一响应类型 |
| 3 | **`beef-crawler.ts` store 直接用 `fetch()`** | 绕过认证层，安全风险 | 迁移到 `createApi` 或 `authFetch` |
| 4 | **310 处 console 语句** | 生产环境信息泄露 | 配置 `vite-plugin-remove-console` 或 ESLint no-console 规则 |

### P1 — 中期优化

| # | 问题 | 影响 | 建议 |
|---|------|------|------|
| 5 | **hooks/ 与 composables/ 职责重叠** | 新人不清楚用哪个，维护混乱 | 统一为 `composables/`，废弃 `hooks/` 目录（或反过来统一为 hooks，视团队习惯） |
| 6 | **40K+ 巨型组件** | 可维护性差，渲染性能隐患 | 按功能区域拆分子组件，目标单个文件 < 20K |
| 7 | **三套颜色体系** | 设计不一致风险 | 统一为 CSS 变量，SCSS 和 Tailwind 都引用同一套令牌 |
| 8 | **176 处 any 类型** | 类型安全不完整 | 按模块逐步替换为具体类型 |
| 9 | **183 处 `:deep()` 选择器** | 样式脆弱，升级风险 | 通用覆盖提取到全局，减少 scoped deep 使用 |

### P2 — 长期改进

| # | 问题 | 影响 | 建议 |
|---|------|------|------|
| 10 | **前端测试仅 11 个** | 重构信心不足 | 为核心 hooks/composables 补充单元测试，目标 vitest ≥ 50 |
| 11 | **store 初始化策略不统一** | 页面加载顺序不可预测 | 制定 store 初始化规范（router guard vs onMounted） |
| 12 | **66 处 localStorage 直接访问** | 无类型安全，无错误处理 | 抽象为 `useStorage` composable，支持类型和默认值 |
| 13 | **Axios 残留（2 处）** | 技术栈不统一 | 迁移到 authFetch/createApi |
| 14 | **Tailwind + SCSS 混用无边界** | 样式风格不一致 | 制定规范：布局/间距用 Tailwind，复杂动画/主题用 SCSS |

---

## 10. 值得保留的好实践

1. **vue-tsc 0 errors** — 严格的 TypeScript 检查是高质量前端的基础
2. **100% `<script setup>`** — 全量使用 Composition API，无 Options API 历史包袱
3. **设计令牌体系** — OKLCH 颜色系统 + 完整的语义色定义
4. **`createApi` 工厂模式** — 当已采用的部分代码质量很高，只需推广
5. **i18n 80% 覆盖** — 国际化意识强，中英双语支持
6. **自动导入** — unplugin-auto-import + vue-components 减少样板代码
7. **DDD 测试模式** — 后端测试的创新模式，前端可借鉴
8. **Vite proxy 6 层规则** — 清晰的代理架构文档

---

## 附录：数据采集方法

本报告基于对 `src/` 目录的静态分析：

- `grep -rn` 模式匹配（类型标注、API 调用、样式选择器等）
- `find + wc -l` 文件大小统计
- 关键配置文件人工审读（`vite.config.ts`、`tsconfig.json`、`package.json`）
- 目录结构遍历
