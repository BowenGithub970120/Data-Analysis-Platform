<!--
  CftcCotSection — CFTC COT 持仓报告 Section (Phase 1)

  展示 Live Cattle + Feeder Cattle 的 COT 持仓数据：
  - 图表1: Live Cattle — Prod_Merc / Managed_Money / Other_Rept 净多持仓趋势
  - 图表2: Feeder Cattle — 同上

  数据源：后端 /api/v1/cattle-global/climate/cftc-cot
  不再自行包裹 ChainSection，由父 Composite 统一包裹。
-->
<template>
  <div class="cftc-section-content" style="display: contents">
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
        :hide-interpretation="true"
      />
      <ChartTableCard
        v-if="feederCattleOption"
        title="Feeder Cattle 持仓（净多 = Long - Short）"
        :meta="{ frequency: '周度', source: 'CFTC', unit: '合约张数' }"
        :option="feederCattleOption"
        height="400px"
        :hide-interpretation="true"
      />
    </template>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { CftcCotPoint } from '@/types/cattle-global'
  import { formatTooltipDate, formatXAxisDate } from '@/utils/cattle-global/date-format'

  defineOptions({ name: 'CftcCotSection' })

  const props = defineProps<{
    data?: { liveCattle: CftcCotPoint[]; feederCattle: CftcCotPoint[] } | null
    loading?: boolean
    error?: string | null
    open: boolean
  }>()

  const hasData = computed(() => {
    return (
      (props.data?.liveCattle && props.data.liveCattle.length > 0) ||
      (props.data?.feederCattle && props.data.feederCattle.length > 0)
    )
  })

  /** 合约张数中文格式化 */
  function formatContracts(v: number): string {
    const abs = Math.abs(v)
    if (abs >= 1e6) return `${(v / 1e6).toFixed(1)}M张`
    if (abs >= 1e3) return `${(v / 1e3).toFixed(1)}K张`
    return `${v}张`
  }

  const colors = [
    '#5470c6',
    '#91cc75',
    '#fac858',
    '#ee6666',
    '#73c0de',
    '#3ba272',
    '#fc8452',
    '#9a60b4',
    '#ea7ccc',
    '#c1232b'
  ]

  function buildCotOption(points: CftcCotPoint[]): EChartsCoreOption | null {
    if (!points || points.length === 0) return null

    const dates = points.map((p) => p.report_date)

    // 计算净多持仓 (Long - Short)
    const prodMercNet = points.map((p) => (p.prod_merc_long || 0) - (p.prod_merc_short || 0))
    const managedMoneyNet = points.map(
      (p) => (p.managed_money_long || 0) - (p.managed_money_short || 0)
    )
    const otherReptNet = points.map((p) => (p.other_rept_long || 0) - (p.other_rept_short || 0))

    const seriesConfig: Array<{
      name: string
      data: number[]
      color: string
      dashed?: boolean
    }> = [
      { name: '生产/贸易商净多', data: prodMercNet, color: colors[0] },
      { name: '管理基金净多', data: managedMoneyNet, color: colors[1] },
      { name: '其他报告净多', data: otherReptNet, color: colors[2], dashed: true }
    ]

    return {
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--art-gray-300, #e6eaeb)',
        textStyle: { color: 'var(--text-primary, #323251)' },
        formatter: (params: any) => {
          const items = Array.isArray(params) ? params : [params]
          if (items.length === 0) return ''
          const dateLabel = formatTooltipDate(items[0].axisValue)
          let html = `<div style="font-weight:bold;margin-bottom:4px">${dateLabel}</div>`
          for (const p of items) {
            const marker = p.marker || ''
            const name = p.seriesName || ''
            const val = p.value != null ? p.value : ''
            const displayVal = typeof val === 'number' ? formatContracts(val) : val
            html += `<div style="margin:2px 0">${marker} ${name}: <strong>${displayVal}</strong></div>`
          }
          return html
        }
      },
      legend: {
        bottom: 34,
        type: 'plain',
        icon: 'circle',
        itemWidth: 8,
        itemHeight: 8,
        itemGap: 14,
        textStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' }
      },
      grid: { left: 48, right: 24, top: 48, bottom: 68 },
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: {
          fontSize: 11,
          color: 'var(--text-secondary, #7987a1)',
          rotate: dates.length > 30 ? 45 : 0,
          formatter: (value: string) => formatXAxisDate(value, dates)
        },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'value',
        name: '净多持仓（合约张数）',
        nameTextStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLabel: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      dataZoom: [
        { type: 'slider', start: 0, end: 100, bottom: 4, height: 16 },
        { type: 'inside', start: 0, end: 100 }
      ],
      series: seriesConfig.map((sc) => ({
        name: sc.name,
        type: 'line',
        data: sc.data,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 2, color: sc.color, type: sc.dashed ? 'dashed' : 'solid' },
        areaStyle: {
          color: sc.color + '14'
        }
      }))
    } as EChartsCoreOption
  }

  const liveCattleOption = computed(() => {
    if (!props.data?.liveCattle) return null
    return buildCotOption(props.data.liveCattle)
  })

  const feederCattleOption = computed(() => {
    if (!props.data?.feederCattle) return null
    return buildCotOption(props.data.feederCattle)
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
