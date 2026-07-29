<template>
  <div class="console-screen">
    <!-- 骨架屏 -->
    <template v-if="loading">
      <div class="console-screen__skeleton-row">
        <ElSkeleton v-for="i in 5" :key="i" :rows="2" animated class="console-screen__skeleton" />
      </div>
      <ElSkeleton :rows="10" animated class="console-screen__skeleton" />
    </template>

    <template v-else>
      <!-- Row 1: KPI 指标条 -->
      <KpiStrip :summary="summary" />

      <!-- Row 2: 主视觉区 -->
      <div class="console-screen__main">
        <PriceTrendChart class="console-screen__main--left" />
        <GlobalCattleMap
          class="console-screen__main--center"
          :map-data="summary.map_data"
        />
        <MacroIndicatorPanel class="console-screen__main--right" />
      </div>

      <!-- Row 3: 详情摘要区 -->
      <div class="console-screen__bottom">
        <BalanceSheetSummary />
        <ChinaImportChart />
        <QuickNavGrid />
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'Console' })

  import KpiStrip from './modules/KpiStrip.vue'
  import PriceTrendChart from './modules/PriceTrendChart.vue'
  import GlobalCattleMap from './modules/GlobalCattleMap.vue'
  import MacroIndicatorPanel from './modules/MacroIndicatorPanel.vue'
  import BalanceSheetSummary from './modules/BalanceSheetSummary.vue'
  import ChinaImportChart from './modules/ChinaImportChart.vue'
  import QuickNavGrid from './modules/QuickNavGrid.vue'
  import { useConsoleData } from './composables/useConsoleData'

  const { summary, loading } = useConsoleData()
</script>

<style lang="scss" scoped>
  .console-screen {
    display: flex;
    flex-direction: column;
    gap: 16px;
    padding: 16px;
    min-height: calc(100vh - 60px);

    &__skeleton-row {
      display: flex;
      gap: 12px;
    }

    &__skeleton {
      flex: 1;
      padding: 16px;
      background: var(--default-box-color);
      border-radius: var(--radius-lg);
    }

    &__main {
      display: flex;
      gap: 16px;
      height: 380px;

      &--left {
        flex: 0 0 22%;
      }

      &--center {
        flex: 1;
      }

      &--right {
        flex: 0 0 22%;
      }
    }

    &__bottom {
      display: flex;
      gap: 16px;
      height: 300px;

      > * {
        flex: 1;
      }
    }
  }
</style>

<style lang="scss">
  /* 大屏共享卡片样式（非 scoped，供子组件使用） */
  .console-card {
    position: relative;
    display: flex;
    flex-direction: column;
    padding: 16px;
    background: var(--default-box-color);
    border: 1px solid var(--default-border);
    border-radius: var(--radius-lg);
    box-shadow: var(--shadow-xs);
    overflow: hidden;
    transition: border-color 0.2s, box-shadow 0.2s;

    &--clickable {
      cursor: pointer;

      &:hover {
        border-color: var(--art-primary);
        box-shadow: var(--shadow-sm);
      }
    }

    &__header {
      display: flex;
      flex-direction: column;
      gap: 2px;
      margin-bottom: 12px;
    }

    &__title {
      font-size: 14px;
      font-weight: 600;
      color: var(--text-primary);
      line-height: 22px;
    }

    &__desc {
      font-size: 12px;
      color: var(--text-muted);
      line-height: 18px;
    }
  }
</style>
<template>
  <div class="<template>
  <div class="console-screen">
    <!-- 页面标题区 -->
    <header class="console-screen__header">
