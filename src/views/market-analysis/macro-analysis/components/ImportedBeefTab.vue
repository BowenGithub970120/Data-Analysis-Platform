<template>
  <div class="imported-beef-tab">
    <div class="imported-beef-toolbar">
      <span class="imported-beef-toolbar-title">进口牛肉分析</span>
    </div>

    <div class="imported-arbitrage-section">
      <BeefSetArbitrageChart />
    </div>

    <div class="imported-part-spread-section">
      <PartSpreadArbitrageChart />
    </div>

    <div class="imported-same-factory-section">
      <Suspense>
        <SameFactoryPartChart />
        <template #fallback>
          <div class="imported-beef-loading">
            <ElSkeleton :rows="6" animated />
          </div>
        </template>
      </Suspense>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { defineAsyncComponent } from 'vue'

  defineOptions({ name: 'ImportedBeefTab' })

  const BeefSetArbitrageChart = defineAsyncComponent(() => import('./BeefSetArbitrageChart.vue'))
  const PartSpreadArbitrageChart = defineAsyncComponent(
    () => import('./PartSpreadArbitrageChart.vue')
  )
  const SameFactoryPartChart = defineAsyncComponent(
    () => import('./SameFactoryPartChart.vue')
  )
</script>

<style scoped lang="scss">
  .imported-beef-tab {
    padding: 0;

    .imported-beef-toolbar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 12px 16px;
      margin-bottom: 16px;
      background: var(--el-bg-color, #fff);
      border: 1px solid var(--el-border-color-lighter, var(--art-gray-300));
      border-radius: var(--radius-lg);

      &-title {
        font-size: 16px;
        font-weight: 600;
        color: var(--el-text-color-primary, var(--art-gray-900));
      }
    }

    .imported-arbitrage-section {
      margin-top: 16px;
    }

    .imported-part-spread-section {
      margin-top: 16px;
    }

    .imported-same-factory-section {
      margin-top: 16px;
    }

    .imported-beef-loading {
      padding: 16px;
      background: var(--el-bg-color, #fff);
      border: 1px solid var(--el-border-color-lighter, #ebeef5);
      border-radius: var(--radius-lg);
    }
  }
</style>
