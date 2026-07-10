# cattle-global 菜单 Tab 架构统一实施计划

> 日期: 2026-07-10 | 基于设计文档: `artifacts/2026-07-10-cattle-global-architecture-design.md`

## 目标

将 cattle-global 菜单下 4 个 Dashboard（Brazil/Argentina/Country/Climate）通过统一的 `BaseDashboard` 壳 + 集中 `chain-sections.ts` 配置 + Pinia store 调度数据加载，达到：

- 4 个 dashboard 模板代码 ≤ 50 行
- 加新国家/新链段只改 1-2 个文件
- 改动前后视觉/交互像素级一致

## 实施步骤

### Step 1: 备份现有文件到桌面

```powershell
$dest = "C:\Users\Scarcity\Desktop\backup-cattle-global-arch-2026-07-10"
New-Item -ItemType Directory -Path $dest -Force

Copy-Item "src\views\market-analysis\cattle-global\components\ArgentinaDashboard.vue" $dest
Copy-Item "src\views\market-analysis\cattle-global\components\BrazilDashboard.vue" $dest
Copy-Item "src\views\market-analysis\cattle-global\components\CountryDashboard.vue" $dest
Copy-Item "src\views\market-analysis\cattle-global\components\ClimateDashboard.vue" $dest
Copy-Item "src\views\market-analysis\cattle-global\index.vue" $dest
Copy-Item "src\views\market-analysis\cattle-global\components\charts\SubTabContent.vue" $dest
Copy-Item "src\store\modules\cattle-global.ts" $dest
Copy-Item "src\store\modules\cattle-global-helpers*" $dest -ErrorAction SilentlyContinue
Copy-Item "src\store\modules\cattle-global-types*" $dest -ErrorAction SilentlyContinue
```

### Step 2: 扩展 Pinia store

在 `src/store/modules/cattle-global.ts` 中新增：

- `dashboardData: Record<OuterTabName, any | null>` — 缓存
- `dashboardLoading: Record<OuterTabName, boolean>` — 加载态
- `dashboardError: Record<OuterTabName, string | null>` — 错误态
- `dashboardTimestamp: Record<OuterTabName, string | null>` — 更新时间
- `loadTabData(tab, opts?)` — 统一加载函数
  - 命中缓存则跳过（除非 `force: true`）
  - 加载时设 `loading=true`，完成设 `data`
  - 失败时 `error=message`

### Step 3: 新建 `chain-sections.ts`

新文件 `src/views/market-analysis/cattle-global/components/dashboard/chain-sections.ts`：

- 导出 `ChainSectionConfig` 类型
- 导出 `BRAZIL_CHAIN_SECTIONS` / `ARGENTINA_CHAIN_SECTIONS` / `COUNTRY_CHAIN_SECTIONS` / `CLIMATE_CHAIN_SECTIONS` 4 个常量

### Step 4: 新建 `dashboard-loaders.ts`

新文件 `src/views/market-analysis/cattle-global/components/dashboard/dashboard-loaders.ts`：

- 导出 `DASHBOARD_LOADERS: Record<OuterTabName, Loader>`
- 9 个 tab 对应 9 个 loader（brazil/argentina/6 国家/ climate）

### Step 5: 新建 `BaseDashboard.vue`

新文件 `src/views/market-analysis/cattle-global/components/dashboard/BaseDashboard.vue`：

- Props: `data, loading, error, sections, skeletonRows, emptyTitle, emptyDescription, errorDescription`
- 4 态：loading / error / empty / data
- 触发 `@retry` 事件给父级
- 渲染 `#impact` 插槽
- 渲染 `<ChainSection>` for each section
- 默认渲染 section component，优先使用 `#section-{key}` 插槽

### Step 6: 重构 CountryDashboard

替换 `src/views/market-analysis/cattle-global/components/CountryDashboard.vue` 为薄壳：

- 仅 30-50 行
- 使用 BaseDashboard + COUNTRY_CHAIN_SECTIONS

### Step 7: 重构 BrazilDashboard

替换 `BrazilDashboard.vue` 为薄壳：

- 使用 BaseDashboard + BRAZIL_CHAIN_SECTIONS
- 用 `#section-downstream` 插槽 + downstreamRef 保留 B3 默认月逻辑

### Step 8: 重构 ArgentinaDashboard

替换 `ArgentinaDashboard.vue` 为薄壳。

### Step 9: 重构 ClimateDashboard

替换 `ClimateDashboard.vue` 为薄壳：

- 使用 BaseDashboard + CLIMATE_CHAIN_SECTIONS
- 用 `#impact` 插槽渲染"影响传导速查卡"

### Step 10: 新建 `DashboardForTab.vue`

新文件 `src/views/market-analysis/cattle-global/components/dashboard/DashboardForTab.vue`：

- Props: `tab: OuterTabName`
- 内部根据 tab 选 4 个 dashboard 之一渲染
- 监听 `@retry` 事件，调用 `store.loadTabData(tab, { force: true })`

### Step 11: 简化 `index.vue`

修改 `src/views/market-analysis/cattle-global/index.vue`：

- 删除 4 个 `defineAsyncComponent` 导入
- 删除 4 个 dashboard 的手动加载逻辑
- 用 `<DashboardForTab :tab="activeTab" />` 替换模板内的 if-else
- 保留 header / dateRange / outerTabs 逻辑
- watch `activeTab, dateRange` 触发 `store.loadTabData`

### Step 12: 验证

- 运行 `npx vue-tsc --noEmit` 确认 0 错误
- 手动切换 4 个 tab 视觉对比（Brazil/Argentina/Country/Climate）
- 验证缓存：切换 tab 后切回，data 仍存在

## 提交策略

每完成 Step 5-9 一个 dashboard 迁移做一次 git commit：

- Step 2: `refactor(cattle-global): extend store with per-tab data state`
- Step 3+4: `refactor(cattle-global): centralize chain section config + loaders`
- Step 5: `refactor(cattle-global): add BaseDashboard shell`
- Step 6: `refactor(cattle-global): migrate CountryDashboard to BaseDashboard`
- Step 7: `refactor(cattle-global): migrate BrazilDashboard to BaseDashboard`
- Step 8: `refactor(cattle-global): migrate ArgentinaDashboard to BaseDashboard`
- Step 9: `refactor(cattle-global): migrate ClimateDashboard to BaseDashboard`
- Step 10+11: `refactor(cattle-global): simplify index.vue with DashboardForTab`

## 备份恢复

若任何 step 失败导致显示异常：

```powershell
# 恢复单个文件
Copy-Item "C:\Users\Scarcity\Desktop\backup-cattle-global-arch-2026-07-10\BrazilDashboard.vue" `
  "src\views\market-analysis\cattle-global\components\BrazilDashboard.vue" -Force
```

## 兼容性保证

| 行为                                 | 保留方式                                       |
| ------------------------------------ | ---------------------------------------------- |
| Brazil B3 默认月                     | `#section-downstream` 插槽 + downstreamRef     |
| Climate 速查卡                       | `#impact` 插槽                                 |
| Argentina/Brazil downstream 默认折叠 | sections 中 `defaultOpen: false`               |
| Climate E 段默认折叠                 | CLIMATE_CHAIN_SECTIONS 中 `defaultOpen: false` |
| 各国 skeleton rows 差异              | BaseDashboard `skeletonRows` prop              |
| 各国 empty 文案差异                  | BaseDashboard `emptyTitle/Description` props   |
| defineAsyncComponent                 | sections[].component 支持 `() => import(...)`  |
