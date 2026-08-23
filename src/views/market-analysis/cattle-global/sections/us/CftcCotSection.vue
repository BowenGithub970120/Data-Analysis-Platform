<!--
  CftcCotSection — CFTC COT 持仓报告 Section (Phase 1 + C1 增强)

  展示 Live Cattle + Feeder Cattle 的 COT 持仓数据：
  - 图表1: Live Cattle — 净多持仓 + Spread + OI 面积图 + OI变化柱状图 + 集中度饼图
  - 图表2: Feeder Cattle — 同上

  数据源：后端 /api/v1/cattle-global/climate/cftc-cot
  不再自行包裹 ChainSection，由父 Composite 统一包裹。

  C1 增强 (2026-07):
  - 持仓量OI面积图：用 open_interest 字段展示市场深度
  - OI变化柱状图：用 change_oi 字段，红涨绿跌
  - 集中度饼图：用 conc_gross_le4_long / conc_gross_se4_short
  - Spread折线：在净多图中增加 managed_money_spread 虚线
  - Tooltip增强：显示 report_type 和 source_report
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
      <!-- Live Cattle 净多持仓图（含 Spread） -->
      <ChartTableCard
        v-if="liveCattleNetOption"
        title="活牛 持仓（净多 + Spread）"
        :meta="{
          frequency: '周度',
          source: 'CFTC',
          unit: '合约张数',
          updateFrequency: '每周六（周五美东15:30发布）'
        }"
        :option="liveCattleNetOption"
        height="400px"
        :hide-interpretation="true"
      />
      <!-- Live Cattle OI 面积图 -->
      <ChartTableCard
        v-if="liveCattleOIOption"
        title="活牛 持仓量 (未平仓合约)"
        :meta="{
          frequency: '周度',
          source: 'CFTC',
          unit: '合约张数',
          updateFrequency: '每周六（周五美东15:30发布）'
        }"
        :option="liveCattleOIOption"
        height="300px"
        :hide-interpretation="true"
      />
      <!-- Live Cattle OI 变化柱状图 -->
      <ChartTableCard
        v-if="liveCattleOICHGOption"
        title="活牛 持仓变化"
        :meta="{
          frequency: '周度',
          source: 'CFTC',
          unit: '合约张数',
          updateFrequency: '每周六（周五美东15:30发布）'
        }"
        :option="liveCattleOICHGOption"
        height="280px"
        :hide-interpretation="true"
      />
      <!-- Live Cattle 集中度折线图 -->
      <ChartTableCard
        v-if="liveCattleConcOption"
        title="活牛 持仓集中度（前4大多/空头占比）"
        :meta="{
          frequency: '周度',
          source: 'CFTC',
          unit: '%',
          updateFrequency: '每周六（周五美东15:30发布）'
        }"
        :option="liveCattleConcOption"
        height="400px"
        :hide-interpretation="true"
      />
      <!-- Feeder Cattle 净多持仓图（含 Spread） -->
      <ChartTableCard
        v-if="feederCattleNetOption"
        title="育肥牛 持仓（净多 + Spread）"
        :meta="{
          frequency: '周度',
          source: 'CFTC',
          unit: '合约张数',
          updateFrequency: '每周六（周五美东15:30发布）'
        }"
        :option="feederCattleNetOption"
        height="400px"
        :hide-interpretation="true"
      />
      <!-- Feeder Cattle OI 面积图 -->
      <ChartTableCard
        v-if="feederCattleOIOption"
        title="育肥牛 持仓量 (未平仓合约)"
        :meta="{
          frequency: '周度',
          source: 'CFTC',
          unit: '合约张数',
          updateFrequency: '每周六（周五美东15:30发布）'
        }"
        :option="feederCattleOIOption"
        height="300px"
        :hide-interpretation="true"
      />
      <!-- Feeder Cattle OI 变化柱状图 -->
      <ChartTableCard
        v-if="feederCattleOICHGOption"
        title="育肥牛 持仓变化"
        :meta="{
          frequency: '周度',
          source: 'CFTC',
          unit: '合约张数',
          updateFrequency: '每周六（周五美东15:30发布）'
        }"
        :option="feederCattleOICHGOption"
        height="280px"
        :hide-interpretation="true"
      />
      <!-- Feeder Cattle 集中度折线图 -->
      <ChartTableCard
        v-if="feederCattleConcOption"
        title="育肥牛 持仓集中度（前4大多/空头占比）"
        :meta="{
          frequency: '周度',
          source: 'CFTC',
          unit: '%',
          updateFrequency: '每周六（周五美东15:30发布）'
        }"
        :option="feederCattleConcOption"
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
  import { PALETTE, ZOOM_GRID, createDataZoom } from '@/utils/cattle-global/echarts/common'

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
    if (abs >= 1e6) return `${(v / 1e6).toFixed(1)}万张`
    if (abs >= 1e3) return `${(v / 1e3).toFixed(1)}千张`
    return `${v}张`
  }

  /** 构建净多持仓 + Spread 折线图 */
  function buildNetPositionOption(
    points: CftcCotPoint[],
    _title: string
  ): EChartsCoreOption | null {
    if (!points || points.length === 0) return null

    const dates = points.map((p) => p.report_date)

    const prodMercNet = points.map((p) => (p.prod_merc_long || 0) - (p.prod_merc_short || 0))
    const managedMoneyNet = points.map(
      (p) => (p.managed_money_long || 0) - (p.managed_money_short || 0)
    )
    const otherReptNet = points.map((p) => (p.other_rept_long || 0) - (p.other_rept_short || 0))
    const spreadData = points.map((p) => p.managed_money_spread ?? null)

    // 为 tooltip 附加元数据
    const _enrichedDates = points.map((p, i) => ({
      value: p.report_date,
      report_type: p.report_type,
      source_report: p.source_report,
      // 附加各系列值用于 tooltip
      prodMercNet: prodMercNet[i],
      managedMoneyNet: managedMoneyNet[i],
      otherReptNet: otherReptNet[i],
      spread: spreadData[i]
    }))

    const isMultiYear = dates.length > 24

    return {
      tooltip: {
        trigger: 'axis',
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any) => {
          const items = Array.isArray(params) ? params : [params]
          if (items.length === 0) return ''
          const dateLabel = formatTooltipDate(items[0].axisValue, dates)
          let html = `<div style="font-weight:bold;margin-bottom:4px">${dateLabel}</div>`
          for (const p of items) {
            const marker = p.marker || ''
            const name = p.seriesName || ''
            const val = p.value != null ? p.value : ''
            const displayVal = typeof val === 'number' ? formatContracts(val) : val
            html += `<div style="margin:2px 0">${marker} ${name}: <strong>${displayVal}</strong></div>`
          }
          // 附加 report_type / source_report（从第一条数据获取）
          const idx = items[0]?.dataIndex
          if (idx != null && points[idx]) {
            const pt = points[idx]
            if (pt.report_type || pt.source_report) {
              html += `<div style="margin-top:4px;font-size:11px;color:var(--el-text-color-placeholder)">`
              if (pt.report_type) html += `报告类型: ${pt.report_type} `
              if (pt.source_report) html += `| 来源: ${pt.source_report}`
              html += `</div>`
            }
          }
          return html
        }
      },
      legend: {
        bottom: 0,
        type: 'scroll',
        textStyle: { fontSize: 11 }
      },
      grid: isMultiYear
        ? { ...ZOOM_GRID }
        : { left: 60, right: 20, top: 40, bottom: 60, containLabel: true },
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: {
          rotate: dates.length > 30 ? 45 : 0,
          formatter: (value: string) => formatXAxisDate(value, dates)
        }
      },
      yAxis: {
        type: 'value',
        name: '净多持仓（合约张数）',
        nameTextStyle: { fontSize: 11, color: '#888' }
      },
      ...(isMultiYear ? { dataZoom: createDataZoom(dates) } : {}),
      series: [
        {
          name: '生产/贸易商净多',
          type: 'line',
          data: prodMercNet,
          smooth: true,
          symbol: 'none',
          lineStyle: { width: 2, color: PALETTE[0] },
          areaStyle: { color: PALETTE[0] + '14' }
        },
        {
          name: '管理基金净多',
          type: 'line',
          data: managedMoneyNet,
          smooth: true,
          symbol: 'none',
          lineStyle: { width: 2, color: PALETTE[1] }
        },
        {
          name: '其他报告净多',
          type: 'line',
          data: otherReptNet,
          smooth: true,
          symbol: 'none',
          lineStyle: { width: 2, color: PALETTE[2], type: 'dashed' }
        },
        {
          name: '管理基金 Spread',
          type: 'line',
          data: spreadData,
          smooth: true,
          symbol: 'none',
          lineStyle: { width: 1.5, color: PALETTE[3], type: 'dotted' },
          connectNulls: true
        }
      ]
    } as EChartsCoreOption
  }

  /** 构建 OI 持仓量面积图 */
  function buildOIAreaOption(points: CftcCotPoint[], _title: string): EChartsCoreOption | null {
    if (!points || points.length === 0) return null
    const dates = points.map((p) => p.report_date)
    const oiData = points.map((p) => p.open_interest ?? null)

    const isMultiYear = dates.length > 24

    return {
      tooltip: {
        trigger: 'axis',
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any) => {
          const items = Array.isArray(params) ? params : [params]
          if (items.length === 0) return ''
          const dateLabel = formatTooltipDate(items[0].axisValue, dates)
          let html = `<div style="font-weight:bold;margin-bottom:4px">${dateLabel}</div>`
          for (const p of items) {
            const val = typeof p.value === 'number' ? formatContracts(p.value) : p.value
            html += `<div style="margin:2px 0">${p.marker} ${p.seriesName}: <strong>${val}</strong></div>`
          }
          const idx = items[0]?.dataIndex
          if (idx != null && points[idx]) {
            const pt = points[idx]
            if (pt.report_type || pt.source_report) {
              html += `<div style="margin-top:4px;font-size:11px;color:var(--el-text-color-placeholder)">`
              if (pt.report_type) html += `报告类型: ${pt.report_type} `
              if (pt.source_report) html += `| 来源: ${pt.source_report}`
              html += `</div>`
            }
          }
          return html
        }
      },
      legend: {
        bottom: 0,
        type: 'scroll',
        textStyle: { fontSize: 11 }
      },
      grid: isMultiYear
        ? { ...ZOOM_GRID }
        : { left: 60, right: 20, top: 40, bottom: 60, containLabel: true },
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: {
          rotate: dates.length > 30 ? 45 : 0,
          formatter: (value: string) => formatXAxisDate(value, dates)
        }
      },
      yAxis: {
        type: 'value',
        name: '持仓量（合约张数）',
        nameTextStyle: { fontSize: 11, color: '#888' }
      },
      ...(isMultiYear ? { dataZoom: createDataZoom(dates) } : {}),
      series: [
        {
          name: '未平仓合约',
          type: 'line',
          data: oiData,
          smooth: true,
          symbol: 'none',
          connectNulls: true,
          lineStyle: { width: 2, color: PALETTE[4] },
          areaStyle: {
            color: {
              type: 'linear',
              x: 0,
              y: 0,
              x2: 0,
              y2: 1,
              colorStops: [
                { offset: 0, color: PALETTE[4] + '40' },
                { offset: 1, color: PALETTE[4] + '05' }
              ]
            }
          }
        }
      ]
    } as EChartsCoreOption
  }

  /** 构建 OI 变化柱状图（红涨绿跌） */
  function buildOIChangeBarOption(
    points: CftcCotPoint[],
    _title: string
  ): EChartsCoreOption | null {
    if (!points || points.length === 0) return null
    const dates = points.map((p) => p.report_date)
    const changeData = points.map((p) => p.change_oi ?? 0)

    const isMultiYear = dates.length > 24

    return {
      tooltip: {
        trigger: 'axis',
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any) => {
          const items = Array.isArray(params) ? params : [params]
          if (items.length === 0) return ''
          const dateLabel = formatTooltipDate(items[0].axisValue, dates)
          let html = `<div style="font-weight:bold;margin-bottom:4px">${dateLabel}</div>`
          for (const p of items) {
            const val = typeof p.value === 'number' ? formatContracts(p.value) : p.value
            html += `<div style="margin:2px 0">${p.marker} ${p.seriesName}: <strong>${val}</strong></div>`
          }
          return html
        }
      },
      legend: { show: false },
      grid: isMultiYear
        ? { ...ZOOM_GRID }
        : { left: 60, right: 20, top: 40, bottom: 60, containLabel: true },
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: {
          rotate: dates.length > 30 ? 45 : 0,
          formatter: (value: string) => formatXAxisDate(value, dates)
        }
      },
      yAxis: {
        type: 'value',
        name: '持仓变化（合约张数）',
        nameTextStyle: { fontSize: 11, color: '#888' }
      },
      ...(isMultiYear ? { dataZoom: createDataZoom(dates) } : {}),
      series: [
        {
          name: '持仓变化',
          type: 'bar',
          data: changeData,
          itemStyle: {
            // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
            color: (params: any) => {
              const v = changeData[params.dataIndex]
              return v >= 0 ? PALETTE[7] : PALETTE[3]
            }
          }
        }
      ]
    } as EChartsCoreOption
  }

  /** 构建集中度折线图（全部历史数据，前4大多头/空头占比趋势） */
  function buildConcentrationLineOption(
    points: CftcCotPoint[],
    _title: string
  ): EChartsCoreOption | null {
    if (!points || points.length === 0) return null

    // 过滤有集中度数据的点
    const valid = points.filter(
      (p) => (p.conc_gross_le4_long ?? 0) > 0 || (p.conc_gross_se4_short ?? 0) > 0
    )
    if (valid.length === 0) return null

    const dates = valid.map((p) => p.report_date)
    const isMultiYear = dates.length > 52

    const longData = valid.map((p) => p.conc_gross_le4_long ?? 0)
    const shortData = valid.map((p) => p.conc_gross_se4_short ?? 0)

    return {
      tooltip: {
        trigger: 'axis',
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any[]) => {
          if (!params || params.length === 0) return ''
          const date = formatTooltipDate(String(params[0].axisValue ?? ''), dates)
          let html = `<div style="font-weight:600;margin-bottom:4px">${date}</div>`
          for (const p of params) {
            html += `<div style="display:flex;align-items:center;gap:6px">
              <span style="width:8px;height:8px;border-radius:50%;background:${p.color};display:inline-block"></span>
              ${p.seriesName}: ${p.value}%</div>`
          }
          return html
        }
      },
      legend: { bottom: 0, type: 'scroll' },
      grid: isMultiYear
        ? { ...ZOOM_GRID }
        : { left: 60, right: 20, top: 40, bottom: 60, containLabel: true },
      ...(isMultiYear ? { dataZoom: createDataZoom(dates) } : {}),
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: {
          rotate: isMultiYear ? 0 : 30,
          interval: isMultiYear ? 'auto' : Math.max(1, Math.floor(dates.length / 12)),
          formatter: (value: string) => formatXAxisDate(value, dates)
        },
        boundaryGap: false
      },
      yAxis: {
        type: 'value',
        name: '%',
        min: 0,
        max: 100
      },
      series: [
        {
          name: '前4大多头占比',
          type: 'line',
          data: longData,
          symbol: 'none',
          lineStyle: { width: 1.5, color: PALETTE[0] },
          areaStyle: { color: PALETTE[0] + '14' }
        },
        {
          name: '前4大空头占比',
          type: 'line',
          data: shortData,
          symbol: 'none',
          lineStyle: { width: 1.5, color: PALETTE[3] },
          areaStyle: { color: PALETTE[3] + '14' }
        }
      ]
    } as EChartsCoreOption
  }

  // ── Live Cattle Options ──

  const liveCattleNetOption = computed(() => {
    if (!props.data?.liveCattle) return null
    return buildNetPositionOption(props.data.liveCattle, 'Live Cattle')
  })

  const liveCattleOIOption = computed(() => {
    if (!props.data?.liveCattle) return null
    const hasOI = props.data.liveCattle.some((p) => p.open_interest != null)
    if (!hasOI) return null
    return buildOIAreaOption(props.data.liveCattle, 'Live Cattle')
  })

  const liveCattleOICHGOption = computed(() => {
    if (!props.data?.liveCattle) return null
    const hasChange = props.data.liveCattle.some((p) => p.change_oi != null)
    if (!hasChange) return null
    return buildOIChangeBarOption(props.data.liveCattle, 'Live Cattle')
  })

  const liveCattleConcOption = computed(() => {
    if (!props.data?.liveCattle) return null
    return buildConcentrationLineOption(props.data.liveCattle, 'Live Cattle')
  })

  // ── Feeder Cattle Options ──

  const feederCattleNetOption = computed(() => {
    if (!props.data?.feederCattle) return null
    return buildNetPositionOption(props.data.feederCattle, 'Feeder Cattle')
  })

  const feederCattleOIOption = computed(() => {
    if (!props.data?.feederCattle) return null
    const hasOI = props.data.feederCattle.some((p) => p.open_interest != null)
    if (!hasOI) return null
    return buildOIAreaOption(props.data.feederCattle, 'Feeder Cattle')
  })

  const feederCattleOICHGOption = computed(() => {
    if (!props.data?.feederCattle) return null
    const hasChange = props.data.feederCattle.some((p) => p.change_oi != null)
    if (!hasChange) return null
    return buildOIChangeBarOption(props.data.feederCattle, 'Feeder Cattle')
  })

  const feederCattleConcOption = computed(() => {
    if (!props.data?.feederCattle) return null
    return buildConcentrationLineOption(props.data.feederCattle, 'Feeder Cattle')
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
