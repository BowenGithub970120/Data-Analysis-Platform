<!--
  WasdeSection — USDA WASDE 月度供需报告 Section

  展示 WASDE 月度供需预估数据（玉米/大豆/豆粕/小麦）。
  包含主图表（供需多指标折线图）和子图表（库存消费比）。
  不自行包裹 ChainSection，由父级 GlobalDashboard 包裹。
-->
<template>
  <div class="wasde-section-content" style="display: contents">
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
      <span class="empty-text">暂无 WASDE 供需数据，请先触发数据采集</span>
    </div>

    <!-- 数据态 -->
    <template v-else>
      <!-- 筛选器行 -->
      <div class="wasde-filters">
        <el-select
          v-model="selectedCommodity"
          class="wasde-commodity-select"
          placeholder="选择品种"
          size="default"
        >
          <el-option
            v-for="c in availableCommodities"
            :key="c"
            :label="commodityLabels[c] ?? c"
            :value="c"
          />
        </el-select>

        <el-select
          v-model="selectedMetrics"
          class="wasde-metric-select"
          placeholder="选择指标"
          multiple
          collapse-tags
          collapse-tags-tooltip
          size="default"
        >
          <el-option
            v-for="m in availableMetrics"
            :key="m"
            :label="metricLabels[m] ?? m"
            :value="m"
          />
        </el-select>
      </div>

      <!-- 主图表：供需数据多折线图 -->
      <ChartTableCard
        v-if="chartOption"
        :title="`${commodityLabel} 供需预估`"
        :meta="{
          frequency: '月度',
          source: 'USDA WASDE',
          unit: metaUnit,
          updateFrequency: '每月12-13号（10-12号发布）'
        }"
        :option="chartOption"
        height="400px"
        :hide-interpretation="true"
      />

      <!-- 子图表：库存消费比 -->
      <ChartTableCard
        v-if="stockToUseOption"
        :title="`${commodityLabel} 库存消费比`"
        :meta="{
          frequency: '月度',
          source: 'USDA WASDE',
          unit: '%',
          updateFrequency: '每月12-13号（10-12号发布）'
        }"
        :option="stockToUseOption"
        height="340px"
        :hide-interpretation="true"
      />
    </template>
  </div>
</template>

<script setup lang="ts">
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import { useWasdeData } from '../../composables/use-wasde-data'
  import { WASDE_COMMODITY_LABELS, WASDE_METRIC_LABELS } from '@/utils/cattle-global/wasde-data'

  defineOptions({ name: 'WasdeSection' })

  const {
    selectedCommodity,
    selectedMetrics,
    availableCommodities,
    availableMetrics,
    loading,
    error,
    hasData,
    chartOption,
    stockToUseOption,
    commodityLabel,
    metaUnit
  } = useWasdeData()

  const commodityLabels = WASDE_COMMODITY_LABELS
  const metricLabels = WASDE_METRIC_LABELS
</script>

<style scoped lang="scss">
  .wasde-section-content {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .wasde-filters {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
  }

  .wasde-commodity-select {
    width: 140px;
  }

  .wasde-metric-select {
    min-width: 280px;
    max-width: 480px;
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
