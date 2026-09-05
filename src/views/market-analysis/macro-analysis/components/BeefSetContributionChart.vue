<template>
  <div class="beef-set-contribution-chart">
    <!-- 标题栏 + 视图切换 -->
    <div class="chart-header">
      <span class="chart-title">件套价值构成图 - {{ activeSetName }}</span>
      <ElRadioGroup v-model="viewMode" size="small">
        <ElRadioButton value="gain">日环比</ElRadioButton>
        <ElRadioButton value="amount">绝对金额</ElRadioButton>
      </ElRadioGroup>
    </div>

    <!-- 日环比归因浮动面板（gain 档显示；amount 档隐藏） -->
    <div v-if="viewMode === 'gain'" class="gain-summary">
      <template v-if="dailySummary.valid">
        <div class="gain-summary__headline">
          <span class="gain-summary__label">环比件套价</span>
          <span
            >{{ fmtPrice(dailySummary.prevSetPrice) }} →
            {{ fmtPrice(dailySummary.curSetPrice) }}</span
          >
          <span class="gain-summary__delta">
            （{{ fmtSigned(dailySummary.setDelta) }} 元/公斤,
            {{ fmtSignedPct(setPriceReturnPct) }}）
          </span>
          <span class="gain-summary__dates">
            {{ dailySummary.prevDate }} → {{ dailySummary.curDate }}
          </span>
        </div>
        <ul v-if="topDailyParts.length" class="gain-summary__parts">
          <li v-for="item in topDailyParts" :key="item.part">
            <span class="gain-summary__part-name">{{ item.part }}</span>
            <span class="gain-summary__part-delta">{{ fmtSigned(item.delta) }} 元/公斤</span>
            <span class="gain-summary__part-pct">（{{ fmtSignedPct(item.pct) }}）</span>
          </li>
        </ul>
      </template>
      <span v-else class="gain-summary__hint">环比数据不足：需至少两个有效交易日</span>
    </div>

    <!-- 图表区域（画布常驻；加载/错误/空态用遮罩呈现，避免 init 实例随 v-if 反复重建） -->
    <div class="contribution-stage">
      <div ref="chartRef" class="contribution-stage__chart" />
      <div v-if="loading" class="contribution-stage__overlay">
        <ElSkeleton :rows="6" animated style="width: 100%" />
      </div>
      <div v-else-if="error" class="contribution-stage__overlay">
        <span class="contribution-stage__hint">{{ error }}</span>
      </div>
      <div v-else-if="!contributionData.length" class="contribution-stage__overlay">
        <span class="contribution-stage__hint">暂无匹配数据，请调整筛选条件</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ref, computed, watch, onMounted, onBeforeUnmount } from 'vue'
  import { echarts } from '@/plugins/echarts'
  import { useBeefSetArbitrage } from '../composables/useBeefSetArbitrage'
  import {
    useBeefSetContributionChartOption,
    deriveDailySummary,
    type ContributionPartMeta,
    type ContributionViewMode,
    type DailySummary,
    type DailySummaryPart
  } from '../composables/useBeefSetContributionChartOption'

  defineOptions({ name: 'BeefSetContributionChart' })

  // 单例共享状态：套利图切件套规格 / 改权重 / 换筛选，本组件自动同步，无需任何联动代码
  const { contributionData, setConfigs, activeSetId, loading, error } = useBeefSetArbitrage()

  // 本地视图模式（默认日环比归因）；件套规格 / 权重等控件在套利图里操作共享状态即可
  const viewMode = ref<ContributionViewMode>('gain')

  const activeConfig = computed(
    () => setConfigs.value.find((c) => c.id === activeSetId.value) ?? null
  )

  const activeSetName = computed(() => (activeConfig.value ? activeConfig.value.name : ''))

  // 部位元信息（保留配置顺序，权重降序由 option composable 内部统一处理）
  const partsMeta = computed<ContributionPartMeta[]>(() =>
    activeConfig.value
      ? activeConfig.value.parts.map((p) => ({ part: p.part, weight: p.weight }))
      : []
  )

  const { chartOption } = useBeefSetContributionChartOption({
    contributionData,
    viewMode,
    partsMeta
  })

  // ---- 日环比归因（浮动面板数据）：最新两个有效交易日的环比差分 ----
  const dailySummary = computed<DailySummary>(() => deriveDailySummary(contributionData.value))

  /** 面板主标题的当日涨跌幅：ΔV / 前一有效日件套价 × 100 */
  const setPriceReturnPct = computed<number | null>(() => {
    const summary = dailySummary.value
    if (!summary.valid) return null
    if (summary.prevSetPrice === null || summary.setDelta === null || summary.prevSetPrice === 0) {
      return null
    }
    return (summary.setDelta / summary.prevSetPrice) * 100
  })

  /** 主要贡献部位：按 |delta| 降序取前 4 个 */
  const topDailyParts = computed<DailySummaryPart[]>(() => dailySummary.value.parts.slice(0, 4))

  function fmtPrice(value: number | null): string {
    return value === null ? '—' : Number(value).toFixed(2)
  }

  function fmtSigned(value: number | null): string {
    if (value === null || !Number.isFinite(value)) return '—'
    return `${value > 0 ? '+' : ''}${Number(value).toFixed(2)}`
  }

  function fmtSignedPct(value: number | null): string {
    if (value === null || !Number.isFinite(value)) return '—'
    return `${value > 0 ? '+' : ''}${Number(value).toFixed(1)}%`
  }

  // ---- ECharts ----
  const chartRef = ref<HTMLDivElement | null>(null)
  let chartInstance: echarts.ECharts | null = null

  function updateChart() {
    const option = chartOption.value
    if (!option || Object.keys(option).length === 0) return
    if (!chartRef.value) return
    if (!chartInstance) {
      chartInstance = echarts.init(chartRef.value)
    }
    // true = 不合并，完全替换（视图模式 / 件套规格 / 权重任一变化都以新 option 重绘）
    chartInstance.setOption(option, true)
  }

  function disposeChart() {
    if (chartInstance) {
      chartInstance.dispose()
      chartInstance = null
    }
  }

  // 只 watch chartOption computed；不深 watch contributionData / chartData
  watch(
    chartOption,
    () => {
      updateChart()
    },
    { flush: 'post' }
  )

  const handleResize = () => {
    chartInstance?.resize()
  }

  onMounted(() => {
    window.addEventListener('resize', handleResize, { passive: true })
    updateChart()
  })

  onBeforeUnmount(() => {
    window.removeEventListener('resize', handleResize)
    disposeChart()
  })
</script>

<style scoped lang="scss">
  .beef-set-contribution-chart {
    padding: 16px;
    background: var(--el-bg-color, #fff);
    border: 1px solid var(--el-border-color-lighter, #ebeef5);
    border-radius: var(--radius-lg);

    .chart-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 12px;

      .chart-title {
        font-size: 15px;
        font-weight: 600;
        color: var(--el-text-color-primary, #303133);
      }
    }

    .gain-summary {
      padding: 10px 12px;
      margin-bottom: 12px;
      font-size: 13px;
      line-height: 1.6;
      color: var(--el-text-color-regular, #606266);
      background: var(--el-fill-color-light, #f5f7fa);
      border-radius: 6px;

      &__headline {
        display: flex;
        flex-wrap: wrap;
        gap: 4px 8px;
        align-items: baseline;
      }

      &__label {
        color: var(--el-text-color-secondary, #909399);
      }

      &__delta {
        font-weight: 600;
        color: var(--el-text-color-primary, #303133);
      }

      &__dates {
        font-size: 12px;
        color: var(--el-text-color-secondary, #909399);
      }

      &__parts {
        display: flex;
        flex-wrap: wrap;
        gap: 4px 16px;
        padding: 0;
        margin: 6px 0 0;
        list-style: none;

        li {
          display: inline-flex;
          gap: 4px;
          align-items: baseline;
        }
      }

      &__part-name {
        font-weight: 600;
        color: var(--el-text-color-primary, #303133);
      }

      &__part-pct {
        color: var(--el-text-color-secondary, #909399);
      }

      &__hint {
        color: var(--el-text-color-placeholder, #c0c4cc);
      }
    }

    .contribution-stage {
      position: relative;
      width: 100%;
      min-height: 460px;

      &__chart {
        width: 100%;
        height: 460px;
      }

      &__overlay {
        position: absolute;
        inset: 0;
        z-index: 2;
        display: flex;
        align-items: center;
        justify-content: center;
        padding: 16px;
        background: var(--el-bg-color, #fff);
      }

      &__hint {
        font-size: 14px;
        color: var(--el-text-color-placeholder, #c0c4cc);
      }
    }
  }
</style>
