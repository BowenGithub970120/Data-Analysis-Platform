# market-analysis/\_shared — 共享组件

> 两个市场分析菜单（`macro-analysis` / `cattle-global`）的共享 UI 原子，统一外观与交互。

## 组件清单

| 组件 | 文件 | 职责 |
| --- | --- | --- |
| `ChartTableCard` | `ChartTableCard.vue` | 图表/表格切换 + 放大 + 下载 + 状态三态一体 |
| `chart-kit/ChartTableCard` | `chart-kit/ChartTableCard.vue` | macro-analysis 四件套卡片（放大/导出PNG/导出CSV/表格切换 + 「其他」二次展开），自 macro-analysis 下沉 |
| `chart-kit/LazyChart` | `chart-kit/LazyChart.vue` | 懒加载 ECharts + 放大弹窗（`authPermission` 可配，默认 `market-analysis:macro-analysis`） |
| `EChartsWrapper` | `EChartsWrapper.vue` | ECharts 生命周期（懒加载 / Resize / 事件） |
| `EmptyState` | `EmptyState.vue` | 统一空态 / 错误态（替代 `ElResult`） |
| `KpiCard` | `KpiCard.vue` | KPI 卡片（趋势 + YoY + 激活态） |
| `MarketToolbar` | `MarketToolbar.vue` | 页面级工具栏布局（left / center / right 三段） |

## 设计令牌

| Token                                    | 用途                                     |
| ---------------------------------------- | ---------------------------------------- |
| `--space-3 / --space-4`                  | 卡片内 padding、页面级 gap               |
| `--radius-md / --radius-lg`              | KPI 圆角 8px、图表卡片圆角 12px          |
| `--art-primary / --art-primary-10`       | 主色（按钮 hover / KPI 激活 / 柱状高亮） |
| `--art-error / --art-success`            | 涨/跌色（A股惯例：红涨绿跌）             |
| `--text-primary / --text-muted`          | 标题 / 弱化文字                          |
| `--default-box-color / --default-border` | 卡片底色 / 边框                          |
| `--bg-secondary`                         | 页面底色 / 弱化背景                      |

## 接入示例

```vue
<template>
  <div class="page">
    <MarketToolbar>
      <template #left>
        <ElTabs v-model="tab" type="card">...</ElTabs>
      </template>
      <template #right>
        <ElDatePicker v-model="dateRange" type="monthrange" />
        <span class="mac-toolbar__timestamp">更新于 5 分钟前</span>
      </template>
    </MarketToolbar>

    <h1 class="page-title">{{ activeLabel }}</h1>

    <div class="kpi-row">
      <KpiCard v-for="kpi in kpis" :key="kpi.label" v-bind="kpi" @click="onKpiClick(kpi)" />
    </div>

    <div class="grid">
      <ChartTableCard
        v-for="c in charts"
        :key="c.title"
        v-bind="c"
        :chart-events="c.events"
        @retry="c.refetch()"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ChartTableCard, EChartsWrapper, EmptyState, KpiCard, MarketToolbar } from './'
</script>

<style scoped>
  .page {
    padding: 16px;
    background: var(--bg-secondary);
  }
  .page-title {
    font-size: 20px;
    font-weight: 700;
    color: var(--text-primary);
    margin: 0 0 16px;
  }
  .kpi-row {
    display: flex;
    gap: 12px;
    margin-bottom: 16px;
  }
  .grid {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }
  @media (min-width: 1200px) {
    .grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 16px;
    }
  }
</style>
```

## 不允许的写法

- ❌ 任何文件硬编码 `12px` / `16px` / `#5B8DEF` / `border-radius: 12px`
- ❌ 使用 `ElResult` 作为空态
- ❌ 图表卡片内再嵌 Card
- ❌ 按钮在标题区常驻显示（必须 hover 显隐）

## 兼容壳清单（v1.1 渐进式迁移）

为避免一次性改动导致回归，cattle/macro 菜单的旧文件路径仍保留，**内部是 $attrs 透传壳**，所有既有 import 路径与 props 契约不变。

| 旧路径 | 透传到 | 用途 |
| --- | --- | --- |
| `cattle-global/components/charts/ChartTableCard.vue` | `shared/ChartTableCard` | 透传 title/option/loading/error/meta/height/chartEvents |
| `cattle-global/components/charts/EChartsWrapper.vue` | `shared/EChartsWrapper` | 透传 option + 透传其余 props |
| `macro-analysis/components/ChartTableCard.vue` | `shared/ChartTableCard` | 同上 + 保留 `expandableKey` 占位 |
| `macro-analysis/components/LazyChart.vue` | `shared/EChartsWrapper` | 保留 `ensureLoaded` / `getDataURL` 的 `defineExpose` 转发 |

旧实现备份文件统一以 `.legacy.vue` 后缀命名（如 `_LazyChart.legacy.vue`），保留在原目录备查。 **PR-3 (A5) 之后**：cattle-global / industry-data 的内部消费者已更新为直接 import `_shared/ChartTableCard.vue`（共 8 处），旧路径保留为回滚备份。
