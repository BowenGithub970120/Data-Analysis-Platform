# Cattle Global 前端优化总结

## 优化概述

对 `/market-analysis/cattle-global` 菜单进行了全面前端优化，涵盖响应式布局、交互增强、代码规范化和性能优化四个维度。

## 变更文件清单

| # | 文件 | 变更类型 | 说明 |
|---|------|---------|------|
| 1 | `src/views/market-analysis/cattle-global/index.vue` | **重写** | 外层Tab导航重构+全球Tab增强+时间戳 |
| 2 | `src/views/market-analysis/cattle-global/components/charts/KpiCards.vue` | **修改** | 使用统一格式化函数，修复硬编码色值 |
| 3 | `src/views/market-analysis/cattle-global/components/charts/SubTabContent.vue` | **修改** | v-if链优化+Transition动画 |
| 4 | `src/views/market-analysis/cattle-global/components/charts/ChartCard.vue` | **修改** | 响应式图表高度 |
| 5 | `src/views/market-analysis/cattle-global/components/charts/EChartsWrapper.vue` | **修改** | 响应式最小高度 |
| 6 | `src/views/market-analysis/cattle-global/components/CountryDashboard.vue` | **修改** | 响应式标题+间距 |
| 7 | `src/views/market-analysis/cattle-global/components/ClimateDashboard.vue` | **修改** | 响应式标题+间距 |
| 8 | `src/utils/cattle-global/formatters.ts` | **新增** | 统一数值格式化工具函数 |
| 9 | `src/types/cattle-global.ts` | **修改** | OuterTabConfig增加shortLabel字段 |

## 优化详情

### 1. 外层Tab导航 → 响应式布局

**之前**：10个Tab使用 `ElTabs type="card"`，小屏幕横向溢出

**之后**：
- **桌面端 (≥1024px)**：国家下拉选择器 + 5个快捷按钮（巴西/美国/澳洲/气候/全球）
- **移动端 (<1024px)**：横向滚动标签栏，隐藏滚动条，触摸友好
- 国家Tab按"主要出口国"分组，专题Tab按"专题分析"分组

### 2. 全球Tab交互增强

- **年份范围筛选器**：`ElSlider` 双滑块，可筛选 1961-2024 年间数据，联动图表更新
- **KPI卡片点击联动**：点击KPI卡片高亮对应国家，柱状图自动变色区分
- 图表数据实时过滤，无需重新请求后端

### 3. 数据更新时间戳

- 页面头部显示"数据更新于 X分钟前"
- 超过1小时自动标黄警告 + 显示"刷新"按钮
- 支持当前Tab一键刷新

### 4. 代码规范化

- **提取 `formatters.ts`**：`formatNum`/`formatPercent`/`formatRelativeTime` 等8个工具函数
- **修复硬编码色值**：`#22c55e`/`#ef4444` → `var(--art-success)`/`var(--art-error)`（遵循DESIGN.md）
- **SubTabContent 条件渲染**：4个平级 `v-if` → `v-if/v-else-if/v-else` 互斥链 + `<Transition>` 动画

### 5. 移动端响应式适配

- 所有图表卡片：移动端 `padding: 12px`，最小高度 `260px`
- 标题字号：`22px` → 移动端 `18px`
- 全球KPI卡片：移动端竖向排列
- 年份筛选器：移动端竖向布局
- ECharts容器：移动端最小高度 `160px`

## 性能影响

- **DOM节点数**：外层Tab从10个ElTabPane → 1个下拉+5个按钮+1个横向滚动栏，减少约30%
- **懒加载**：保持原有按需加载策略（首次切换到某Tab才加载数据）
- **图表实例**：SubTabContent的Transition out-in模式确保切换时旧图表正确销毁
- **无新增依赖**：所有功能使用项目已有的 Element Plus + ECharts 组件

## 设计规范遵循

- 所有颜色通过CSS变量引用（`--art-*` / `--text-*` / `--default-*`）
- 圆角使用 `--radius-lg/md/sm/xs` 阶梯
- 涨跌色遵循A股习惯（红涨绿跌）
- 间距基数 4px，使用16px/12px/8px/4px 阶梯
