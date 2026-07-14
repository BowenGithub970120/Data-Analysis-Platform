<!--
  UsaMarketDepthSection — 美国市场深度 Section (T03 P1)

  包含 4 个子图：
  - HayPricesChart: 干草价格折线图
  - WeeklySlaughterChart: 周度屠宰柱状图
  - PackerMarginsChart: 包装厂利润折线图
  - FeedlotCostChart: 育肥成本折线图

  数据源：后端 /api/v1/cattle-global/hay-prices 等 4 个端点。
-->
<template>
  <ChainSection
    chain="market-depth"
    title="美国市场深度"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <div class="market-depth-section-content">
      <!-- 加载态 -->
      <div v-if="loading" class="section-loading">
        <el-skeleton :rows="6" animated />
      </div>

      <!-- 错误态 -->
      <div v-else-if="error" class="section-error">
        <span class="error-text">数据加载失败: {{ error }}</span>
      </div>

      <!-- 空态 -->
      <div v-else-if="!hasAnyData" class="section-empty">
        <span class="empty-text">暂无市场深度数据</span>
      </div>

      <!-- 数据态: 4 个子图 -->
      <template v-else>
        <div v-if="hayPricesData && hayPricesData.length > 0" class="chart-row">
          <HayPricesChart :data="hayPricesData" />
        </div>
        <div v-if="weeklySlaughterData && weeklySlaughterData.length > 0" class="chart-row">
          <WeeklySlaughterChart :data="weeklySlaughterData" />
        </div>
        <div v-if="packerMarginsData && packerMarginsData.length > 0" class="chart-row">
          <PackerMarginsChart :data="packerMarginsData" />
        </div>
        <div v-if="feedlotCostData && feedlotCostData.length > 0" class="chart-row">
          <FeedlotCostChart :data="feedlotCostData" />
        </div>
      </template>
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import ChainSection from '../../components/charts/ChainSection.vue'
  import HayPricesChart from './HayPricesChart.vue'
  import WeeklySlaughterChart from './WeeklySlaughterChart.vue'
  import PackerMarginsChart from './PackerMarginsChart.vue'
  import FeedlotCostChart from './FeedlotCostChart.vue'
  import type { HayPricePoint, WeeklySlaughterPoint, PackerMarginPoint, FeedlotCostPoint } from '@/types/cattle-global'

  defineOptions({ name: 'UsaMarketDepthSection' })

  const props = defineProps<{
    data?: {
      hayPrices?: HayPricePoint[] | null
      weeklySlaughter?: WeeklySlaughterPoint[] | null
      packerMargins?: PackerMarginPoint[] | null
      feedlotCost?: FeedlotCostPoint[] | null
    } | null
    loading?: boolean
    error?: string | null
    open: boolean
  }>()

  defineEmits<{
    (e: 'update:open', value: boolean): void
  }>()

  const hayPricesData = computed(() => props.data?.hayPrices ?? null)
  const weeklySlaughterData = computed(() => props.data?.weeklySlaughter ?? null)
  const packerMarginsData = computed(() => props.data?.packerMargins ?? null)
  const feedlotCostData = computed(() => props.data?.feedlotCost ?? null)

  const hasAnyData = computed(() => {
    return (
      (hayPricesData.value && hayPricesData.value.length > 0) ||
      (weeklySlaughterData.value && weeklySlaughterData.value.length > 0) ||
      (packerMarginsData.value && packerMarginsData.value.length > 0) ||
      (feedlotCostData.value && feedlotCostData.value.length > 0)
    )
  })

  const chartCount = computed(() => {
    let count = 0
    if (hayPricesData.value && hayPricesData.value.length > 0) count++
    if (weeklySlaughterData.value && weeklySlaughterData.value.length > 0) count++
    if (packerMarginsData.value && packerMarginsData.value.length > 0) count++
    if (feedlotCostData.value && feedlotCostData.value.length > 0) count++
    return count
  })
</script>

<style scoped lang="scss">
  .market-depth-section-content {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .chart-row {
    width: 100%;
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
    color: var(--el-color-danger, #f56c6c);
    font-size: 14px;
  }

  .empty-text {
    color: var(--text-muted, #999);
    font-size: 14px;
  }
</style>
