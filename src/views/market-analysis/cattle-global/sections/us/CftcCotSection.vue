<!--
  CftcCotSection — CFTC COT 持仓报告 Section (Phase 1)

  展示 Live Cattle + Feeder Cattle 的 COT 持仓数据：
  - 图表1: Live Cattle — Prod_Merc / Managed_Money / Other_Rept 净多持仓趋势
  - 图表2: Feeder Cattle — 同上

  数据源：后端 /api/v1/cattle-global/climate/cftc-cot
-->
<template>
  <ChainSection
    chain="cftc"
    title="CFTC COT 持仓报告"
    :count="hasData ? 2 : 0"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <div class="cftc-section-content">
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
        <span class="empty-text">暂无 CFTC COT 持仓数据</span>
      </div>

      <!-- 数据态 -->
      <template v-else>
        <ChartTableCard
          v-if="liveCattleOption"
          title="Live Cattle 持仓（净多 = Long - Short）"
          :meta="{ frequency: '周度', source: 'CFTC', unit: '合约张数' }"
          :option="liveCattleOption"
          height="400px"
        />
        <ChartTableCard
          v-if="feederCattleOption"
          title="Feeder Cattle 持仓（净多 = Long - Short）"
          :meta="{ frequency: '周度', source: 'CFTC', unit: '合约张数' }"
          :option="feederCattleOption"
          height="400px"
        />
      </template>
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChainSection from '../../components/charts/ChainSection.vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { CftcCotPoint } from '@/types/cattle-global'
  import { makeTooltipFormatter, formatXAxisDate } from '@/utils/cattle-global/date-format'

  defineOptions({ name: 'CftcCotSection' })

  const props = defineProps<{
    data?: { liveCattle: CftcCotPoint[]; feederCattle: CftcCotPoint[] } | null
    loading?: boolean
    error?: string | null
    open: boolean
  }>()

  defineEmits<{
    (e: 'update:open', value: boolean): void
  }>()

  const hasData = computed(() => {
    return (
      (props.data?.liveCattle && props.data.liveCattle.length > 0) ||
      (props.data?.feederCattle && props.data.feederCattle.length > 0)
    )
  })

  function buildCotOption(points: CftcCotPoint[], title: string): EChartsCoreOption | null {
    if (!points || points.length === 0) return null

    const dates = points.map((p) => p.report_date)

    // 计算净多持仓 (Long - Short)
    const prodMercNet = points.map((p) => (p.prod_merc_long || 0) - (p.prod_merc_short || 0))
    const managedMoneyNet = points.map(
      (p) => (p.managed_money_long || 0) - (p.managed_money_short || 0)
    )
    const otherReptNet = points.map((p) => (p.other_rept_long || 0) - (p.other_rept_short || 0))

    return {
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--border-color, #e0e0e0)',
        textStyle: { color: 'var(--text-primary, #333)', fontSize: 12 },
        formatter: makeTooltipFormatter(dates)
      },
      legend: {
        data: ['Prod/Merc 净多', 'Managed Money 净多', 'Other Rept 净多'],
        top: 0,
        textStyle: { color: 'var(--text-secondary, #666)', fontSize: 12 }
      },
      grid: {
        left: '3%',
        right: '4%',
        bottom: '3%',
        top: 40,
        containLabel: true
      },
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: {
          color: 'var(--text-secondary, #666)',
          fontSize: 11,
          rotate: dates.length > 30 ? 45 : 0,
          formatter: (value: string) => formatXAxisDate(value, dates)
        },
        axisLine: { lineStyle: { color: 'var(--border-color, #e0e0e0)' } }
      },
      yAxis: {
        type: 'value',
        name: '净多持仓（合约张数）',
        nameTextStyle: { color: 'var(--text-secondary, #666)', fontSize: 11 },
        axisLabel: { color: 'var(--text-secondary, #666)', fontSize: 11 },
        splitLine: { lineStyle: { color: 'var(--border-color-light, #f0f0f0)' } }
      },
      series: [
        {
          name: 'Prod/Merc 净多',
          type: 'line',
          data: prodMercNet,
          smooth: true,
          symbol: 'none',
          lineStyle: { width: 2, color: '#10b981' },
          areaStyle: { color: 'rgba(16, 185, 129, 0.08)' }
        },
        {
          name: 'Managed Money 净多',
          type: 'line',
          data: managedMoneyNet,
          smooth: true,
          symbol: 'none',
          lineStyle: { width: 2, color: '#3b82f6' },
          areaStyle: { color: 'rgba(59, 130, 246, 0.08)' }
        },
        {
          name: 'Other Rept 净多',
          type: 'line',
          data: otherReptNet,
          smooth: true,
          symbol: 'none',
          lineStyle: { width: 2, color: '#f59e0b', type: 'dashed' },
          areaStyle: { color: 'rgba(245, 158, 11, 0.05)' }
        }
      ]
    } as EChartsCoreOption
  }

  const liveCattleOption = computed(() => {
    if (!props.data?.liveCattle) return null
    return buildCotOption(props.data.liveCattle, 'Live Cattle')
  })

  const feederCattleOption = computed(() => {
    if (!props.data?.feederCattle) return null
    return buildCotOption(props.data.feederCattle, 'Feeder Cattle')
  })
</script>

<style scoped lang="scss">
  .cftc-section-content {
    display: flex;
    flex-direction: column;
    gap: 16px;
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
