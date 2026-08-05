<!--
  CornWasdeSection — 玉米 WASDE 供需预估 + 库存消费比（嵌入美国 S1 饲料段）

  品种固定为 Corn（玉米），无筛选器。数据通过 useWasdeData() 独立拉取。
  不自行包裹 ChainSection，由父级 USAFeedComposite 包裹。
-->
<template>
  <div class="corn-wasde-section-content">
    <!-- 加载态 -->
    <div v-if="loading" class="section-loading">
      <el-skeleton :rows="4" animated />
    </div>

    <!-- 错误态 -->
    <div v-else-if="error" class="section-error">
      <span class="error-text">数据加载失败: {{ error }}</span>
    </div>

    <!-- 空态 -->
    <div v-else-if="!hasData" class="section-empty">
      <span class="empty-text">暂无 WASDE 玉米供需数据，请先触发数据采集</span>
    </div>

    <!-- 数据态 -->
    <template v-else>
      <div class="corn-charts-row">
        <!-- 主图表：玉米 WASDE 供需预估 -->
        <ChartTableCard
          v-if="chartOption"
          title="玉米供需预估"
          :meta="{
            frequency: '月度',
            source: 'USDA WASDE',
            unit: '百万蒲式耳',
            updateFrequency: '每月12-13号（10-12号发布）'
          }"
          :option="chartOption"
          height="400px"
          :hide-interpretation="true"
          class="corn-chart-half"
        />

        <!-- 子图表：玉米 库存消费比 -->
        <ChartTableCard
          v-if="stockToUseOption"
          title="玉米 库存消费比"
          :meta="{
            frequency: '月度',
            source: 'USDA WASDE',
            unit: '%',
            updateFrequency: '每月12-13号（10-12号发布）'
          }"
          :option="stockToUseOption"
          height="400px"
          :hide-interpretation="true"
          class="corn-chart-half"
        />
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import { useCattleGlobalStore } from '@/store/modules/cattle-global'
  import { useWasdeData } from '../../composables/use-wasde-data'

  defineOptions({ name: 'CornWasdeSection' })

  const cattleStore = useCattleGlobalStore()
  const dateRange = computed(() => {
    if (cattleStore.displayDateStart && cattleStore.displayDateEnd) {
      return { start: cattleStore.displayDateStart, end: cattleStore.displayDateEnd }
    }
    return null
  })

  const { loading, error, hasData, chartOption, stockToUseOption } = useWasdeData(dateRange)
</script>

<style scoped lang="scss">
  .corn-wasde-section-content {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .corn-charts-row {
    display: flex;
    flex-direction: row;
    gap: 16px;
    width: 100%;
  }

  .corn-chart-half {
    flex: 1;
    min-width: 0;
  }

  .section-loading,
  .section-error,
  .section-empty {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 200px;
    padding: 24px;
  }

  .error-text {
    font-size: 14px;
    color: var(--el-color-danger, #f56c6c);
  }

  .empty-text {
    font-size: 14px;
    color: var(--text-muted, #999);
  }
</style>
