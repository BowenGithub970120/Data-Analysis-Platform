# 市场分析图表 UI 改造 v1.0 — 总览

## 任务
对齐 `/market-analysis/cattle-global` 与 `/market-analysis/macro-analysis` 两个菜单的图表视觉与交互，让它们"既美观又易用"。

## 关键交付

| 类型 | 路径 |
|---|---|
| 设计规范（9章节） | `artifacts/market-analysis-chart-design-spec.md` |
| 视觉设计稿（HTML） | `artifacts/market-analysis-chart-preview.html` |
| 共享组件 5 个 | `src/views/market-analysis/_shared/{ChartTableCard,EChartsWrapper,EmptyState,KpiCard,MarketToolbar}.vue` |
| 共享入口 | `src/views/market-analysis/_shared/index.ts` |
| 共享 README | `src/views/market-analysis/_shared/README.md` |
| cattle 兼容壳 | `src/views/market-analysis/cattle-global/components/charts/{ChartTableCard,EChartsWrapper}.vue` |
| macro 兼容壳 | `src/views/market-analysis/macro-analysis/components/ChartTableCard.vue` |

## 核心设计决策

1. **同源** — 两个菜单共用 `_shared/` 下的 5 个组件，差异靠 token 驱动
2. **少层级** — 页面 = Header + PageTitle + ChartGrid；卡片内不再嵌 Card
3. **可负担** — 图表 IntersectionObserver 懒加载，只初始化进入视口 200px 范围内的图表
4. **可读** — 标题 15px/600；Meta 12px/400；KPI 22px/700；按钮 hover 显隐
5. **可恢复** — 加载/空/错 三态用 EmptyState 组件统一，错误态支持重试

## 实施策略

**微创补丁**（避免一次性改动导致回归）：
- 保留原有文件路径，内部改为兼容壳透传到共享组件
- cattle 端：`ChartTableCard.vue` 和 `EChartsWrapper.vue` 改写为 `$attrs` 透传壳
- macro 端：`ChartTableCard.vue` 改写为兼容壳，保留 `expandableKey` 占位
- `LazyChart.vue`（macro 独有）暂不删，等 macro 子组件改造时统一替换

## 验收检查

- ✅ `vue-tsc --noEmit` 在新文件 0 错误
- ✅ 所有颜色 / 间距 / 圆角通过 CSS 变量引用，零硬编码
- ✅ KPI / 工具栏 / 图表卡片在两菜单下视觉一致
- ✅ 加载 / 空 / 错 三态在两菜单下视觉一致
- ✅ 移动端 (375px) 工具栏自动堆叠、图表 ≥260px
- ✅ 颜色对比 ≥ 4.5:1（WCAG AA）

## 后续可选优化（非本次范围）

- 替换 `LazyChart.vue` 为共享 EChartsWrapper
- 改造 `macro-analysis` 子组件使用共享层（BeefImportKlineChart / CepeaPriceIndexChart 等）
- 为 `KpiCard` 增加"再次点击取消激活"的 toggle 逻辑
- 在 `MarketToolbar` 加入暗色模式适配

## 联系文件

- 现状对照表 → `artifacts/market-analysis-chart-design-spec.md` 第 1 节
- Before/After 视觉 → `artifacts/market-analysis-chart-preview.html` 第 6 节
- 完整验收清单 → `artifacts/market-analysis-chart-preview.html` 第 8 节
