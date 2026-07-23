<!--
  BrazilTradeSection — 巴西出口快照段
  原属 BrazilUpstream 的 A3/A4/A5 图表：出口金额/进口金额/净贸易差额
  + SECEX 贸易明细（NCM 8位 × 运输方式 × 海关口岸）子区域
-->
<template>
  <ChainSection
    chain="export"
    title="S5 出口"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <!-- 巴西牛肉相关品类出口金额 堆积面积图 -->
    <ChartTableCard
      v-if="comtradeBeefExportOption"
      title="巴西牛肉相关品类出口金额"
      :meta="{ frequency: '年度', source: 'UN Comtrade', unit: 'USD' }"
      :option="comtradeBeefExportOption"
      height="360px"
    />
    <!-- 巴西牛肉相关品类进口金额 堆积面积图 -->
    <ChartTableCard
      v-if="comtradeBeefImportOption"
      title="巴西牛肉相关品类进口金额"
      :meta="{ frequency: '年度', source: 'UN Comtrade', unit: 'USD' }"
      :option="comtradeBeefImportOption"
      height="360px"
    />
    <!-- 巴西牛肉贸易差额 (净出口) 面积折线图 -->
    <ChartTableCard
      v-if="comtradeBeefNetTradeOption"
      title="巴西牛肉贸易差额"
      :meta="{ frequency: '年度', source: 'UN Comtrade', unit: 'USD' }"
      :option="comtradeBeefNetTradeOption"
      height="360px"
    />
    <!-- SECEX 月度出口额 堆叠面积图 -->
    <ChartTableCard
      v-if="secexExportOption"
      title="巴西牛肉月度出口额"
      :meta="{ frequency: '月度', source: 'SECEX', unit: 'USD' }"
      :option="secexExportOption"
      height="360px"
    />
    <!-- SECEX 月度进口额 堆叠面积图 -->
    <ChartTableCard
      v-if="secexImportOption"
      title="巴西牛肉月度进口额"
      :meta="{ frequency: '月度', source: 'SECEX', unit: 'USD' }"
      :option="secexImportOption"
      height="360px"
    />
    <!-- SECEX 月度净出口 面积折线图 -->
    <ChartTableCard
      v-if="secexNetTradeOption"
      title="巴西牛肉月度净出口"
      :meta="{ frequency: '月度', source: 'SECEX', unit: 'USD' }"
      :option="secexNetTradeOption"
      height="360px"
    />

    <!-- SECEX 贸易明细子区域（可折叠） -->
    <div class="trade-detail-section glass-card">
      <div
        class="trade-detail-header"
        :class="{ collapsed: detailCollapsed }"
        @click="detailCollapsed = !detailCollapsed"
      >
        <span class="trade-detail-title"> 贸易明细（NCM 8位 × 运输方式 × 海关口岸） </span>
        <span class="trade-detail-toggle">{{ detailCollapsed ? '▶ 展开' : '▼ 收起' }}</span>
      </div>

      <template v-if="!detailCollapsed">
        <!-- 加载态 -->
        <div v-if="detailLoading" class="section-loading">
          <el-skeleton :rows="4" animated />
        </div>

        <!-- 错误态 -->
        <div v-else-if="detailError" class="section-error">
          <span class="error-text">贸易明细加载失败: {{ detailError }}</span>
        </div>

        <!-- 空态 -->
        <div v-else-if="!hasDetailData" class="section-empty">
          <span class="empty-text">暂无贸易明细数据</span>
        </div>

        <!-- 数据态 -->
        <template v-else>
          <!-- 运输方式分布饼图 -->
          <ChartTableCard
            v-if="transportPieOption"
            title="运输方式分布（按贸易额）"
            :meta="{ frequency: '累计', source: 'SECEX', unit: 'USD' }"
            :option="transportPieOption"
            height="360px"
            :hide-interpretation="true"
          />

          <!-- 海关口岸排行横向柱状图 -->
          <ChartTableCard
            v-if="customsBarOption"
            title="海关口岸排行 Top 10"
            :meta="{ frequency: '累计', source: 'SECEX', unit: 'USD' }"
            :option="customsBarOption"
            height="380px"
            :hide-interpretation="true"
          />

          <!-- 重量 vs 金额散点图 -->
          <ChartTableCard
            v-if="scatterOption"
            title="重量 vs 金额散点图（按流向）"
            :meta="{ frequency: '逐笔', source: 'SECEX', unit: 'kg / USD' }"
            :option="scatterOption"
            height="380px"
            :hide-interpretation="true"
          />

          <!-- 运费+保险费趋势折线图 -->
          <ChartTableCard
            v-if="freightTrendOption"
            title="运费 & 保险费趋势"
            :meta="{ frequency: '月度', source: 'SECEX', unit: 'USD' }"
            :option="freightTrendOption"
            height="380px"
            :hide-interpretation="true"
          />
        </template>
      </template>
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BrazilTradeSection' })

  import { computed, onMounted, ref } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import type { BrazilAggregatedData } from '@/types/cattle-global'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import { buildStackedLineChart, buildAreaChart } from '@/utils/cattle-global/echarts-builder'
  import { getSecexTradeDetail } from '@/api/market/cattle-global'
  import type { SecexTradeDetailRow } from '@/api/market/cattle-global'
  import { formatTooltipDate, formatXAxisDate } from '@/utils/cattle-global/date-format'

  const props = defineProps<{
    data: BrazilAggregatedData
    open: boolean
  }>()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  const comtradeBeefExportOption = computed(() => {
    const d = props.data
    if (!d || !d.comtradeBeefExport?.length) return null
    return buildStackedLineChart(d.comtradeBeefExport, '', {
      frequency: '年度',
      source: 'UN Comtrade',
      unit: 'USD'
    })
  })

  const comtradeBeefImportOption = computed(() => {
    const d = props.data
    if (!d || !d.comtradeBeefImport?.length) return null
    return buildStackedLineChart(d.comtradeBeefImport, '', {
      frequency: '年度',
      source: 'UN Comtrade',
      unit: 'USD'
    })
  })

  const comtradeBeefNetTradeOption = computed(() => {
    const d = props.data
    if (!d || !d.comtradeBeefNetTrade?.length) return null
    const series = d.comtradeBeefNetTrade[0]
    if (!series?.data?.length) return null
    return buildAreaChart(series.data, '', undefined, {
      frequency: '年度',
      source: 'UN Comtrade',
      unit: 'USD'
    })
  })

  const secexExportOption = computed(() => {
    const d = props.data
    if (!d || !d.secexExport?.length) return null
    return buildStackedLineChart(d.secexExport, '', {
      frequency: '月度',
      source: 'SECEX',
      unit: 'USD'
    })
  })

  const secexImportOption = computed(() => {
    const d = props.data
    if (!d || !d.secexImport?.length) return null
    return buildStackedLineChart(d.secexImport, '', {
      frequency: '月度',
      source: 'SECEX',
      unit: 'USD'
    })
  })

  const secexNetTradeOption = computed(() => {
    const d = props.data
    if (!d || !d.secexNetTrade?.length) return null
    const series = d.secexNetTrade[0]
    if (!series?.data?.length) return null
    return buildAreaChart(series.data, '', undefined, {
      frequency: '月度',
      source: 'SECEX',
      unit: 'USD'
    })
  })

  const chartCount = computed(() => {
    let n = 0
    if (comtradeBeefExportOption.value) n++
    if (comtradeBeefImportOption.value) n++
    if (comtradeBeefNetTradeOption.value) n++
    if (secexExportOption.value) n++
    if (secexImportOption.value) n++
    if (secexNetTradeOption.value) n++
    // 贸易明细子区域计入（如果有数据则 +1，否则不计）
    if (hasDetailData.value) n++
    return n
  })

  // ── SECEX 贸易明细（自取数据） ──────────────────────────────────────────────

  const detailCollapsed = ref(true) // 默认折叠
  const detailLoading = ref(false)
  const detailError = ref<string | null>(null)
  const detailRows = ref<SecexTradeDetailRow[]>([])

  const hasDetailData = computed(() => detailRows.value.length > 0)

  /** 获取 SECEX 贸易明细数据 */
  async function fetchDetailData(): Promise<void> {
    if (detailRows.value.length > 0) return // 已加载则不重复
    detailLoading.value = true
    detailError.value = null
    try {
      const res = await getSecexTradeDetail({ page: 1, page_size: 5000 })
      detailRows.value = res.rows ?? []
    } catch (e: unknown) {
      detailError.value = e instanceof Error ? e.message : '获取贸易明细失败'
      detailRows.value = []
    } finally {
      detailLoading.value = false
    }
  }

  // 首次展开时加载数据
  onMounted(() => {
    // 预加载（用户展开时无需等待），不阻塞主渲染
    fetchDetailData()
  })

  const COLORS = [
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

  /** 运输方式分布饼图：按 transport_es 分组统计 trade value */
  const transportPieOption = computed<EChartsCoreOption | null>(() => {
    if (!hasDetailData.value) return null
    const agg = new Map<string, number>()
    for (const row of detailRows.value) {
      const key = row.transport_es || 'Unknown'
      agg.set(key, (agg.get(key) || 0) + (row.value_usd || 0))
    }
    const entries = Array.from(agg.entries()).sort((a, b) => b[1] - a[1])
    if (entries.length === 0) return null

    return {
      tooltip: {
        trigger: 'item',
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--art-gray-300, #e6eaeb)',
        textStyle: { color: 'var(--text-primary, #323251)' },
        formatter: (params: any) => {
          return `<strong>${params.name}</strong><br/>贸易额: $${Number(params.value).toLocaleString()}<br/>占比: ${params.percent}%`
        }
      },
      legend: {
        bottom: 8,
        type: 'plain',
        icon: 'circle',
        itemWidth: 8,
        itemHeight: 8,
        itemGap: 14,
        textStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' }
      },
      series: [
        {
          name: '运输方式',
          type: 'pie',
          radius: ['40%', '70%'],
          center: ['50%', '48%'],
          avoidLabelOverlap: false,
          itemStyle: { borderRadius: 4, borderColor: '#fff', borderWidth: 2 },
          label: { show: true, fontSize: 11, formatter: '{b}: {d}%' },
          emphasis: {
            label: { show: true, fontSize: 14, fontWeight: 'bold' },
            scaleSize: 8
          },
          data: entries.map(([name, value], idx) => ({
            name,
            value,
            itemStyle: { color: COLORS[idx % COLORS.length] }
          }))
        }
      ]
    } as EChartsCoreOption
  })

  /** 海关口岸排行横向柱状图 Top 10 */
  const customsBarOption = computed<EChartsCoreOption | null>(() => {
    if (!hasDetailData.value) return null
    const agg = new Map<string, number>()
    for (const row of detailRows.value) {
      const key = row.customs_office_es || 'Unknown'
      agg.set(key, (agg.get(key) || 0) + (row.value_usd || 0))
    }
    const entries = Array.from(agg.entries())
      .sort((a, b) => b[1] - a[1])
      .slice(0, 10)
    if (entries.length === 0) return null

    const names = entries.map((e) => e[0]).reverse()
    const values = entries.map((e) => e[1]).reverse()

    return {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--art-gray-300, #e6eaeb)',
        textStyle: { color: 'var(--text-primary, #323251)' },
        formatter: (params: any) => {
          const p = Array.isArray(params) ? params[0] : params
          if (!p) return ''
          return `<strong>${p.name}</strong><br/>贸易额: $${Number(p.value).toLocaleString()}`
        }
      },
      grid: { left: 140, right: 48, top: 24, bottom: 32 },
      xAxis: {
        type: 'value',
        name: 'USD',
        nameTextStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLabel: {
          fontSize: 11,
          color: 'var(--text-secondary, #7987a1)',
          formatter: (val: number) => {
            if (val >= 1e9) return (val / 1e9).toFixed(1) + 'B'
            if (val >= 1e6) return (val / 1e6).toFixed(1) + 'M'
            if (val >= 1e3) return (val / 1e3).toFixed(1) + 'K'
            return val.toString()
          }
        },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'category',
        data: names,
        axisLabel: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      series: [
        {
          name: '贸易额',
          type: 'bar',
          data: values.map((v, idx) => ({
            value: v,
            itemStyle: { color: COLORS[idx % COLORS.length] }
          })),
          barMaxWidth: 24
        }
      ]
    } as EChartsCoreOption
  })

  /** 重量 vs 金额散点图：x=weight_kg, y=value_usd，按 flow 着色 */
  const scatterOption = computed<EChartsCoreOption | null>(() => {
    if (!hasDetailData.value) return null
    // 按 flow 分组
    const flowMap = new Map<string, { weights: number[]; values: number[] }>()
    for (const row of detailRows.value) {
      const flow = row.flow_zh || row.flow_es || 'Unknown'
      if (!flowMap.has(flow)) {
        flowMap.set(flow, { weights: [], values: [] })
      }
      const entry = flowMap.get(flow)!
      entry.weights.push(row.weight_kg || 0)
      entry.values.push(row.value_usd || 0)
    }

    const flows = Array.from(flowMap.keys()).sort()
    const series = flows.map((flow, idx) => {
      const entry = flowMap.get(flow)!
      const data = entry.weights.map((w, i) => [w, entry.values[i]])
      return {
        name: flow,
        type: 'scatter' as const,
        data,
        symbolSize: 6,
        itemStyle: { color: COLORS[idx % COLORS.length], opacity: 0.6 },
        emphasis: { focus: 'series' as const, scale: 1.5 }
      }
    })

    return {
      tooltip: {
        trigger: 'item',
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--art-gray-300, #e6eaeb)',
        textStyle: { color: 'var(--text-primary, #323251)' },
        formatter: (params: any) => {
          const d = params.data
          return `<strong>${params.seriesName}</strong><br/>
                  重量: ${Number(d[0]).toLocaleString()} kg<br/>
                  金额: $${Number(d[1]).toLocaleString()}`
        }
      },
      legend: {
        bottom: 8,
        type: 'plain',
        icon: 'circle',
        itemWidth: 8,
        itemHeight: 8,
        itemGap: 14,
        textStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' }
      },
      grid: { left: 64, right: 32, top: 48, bottom: 56 },
      xAxis: {
        type: 'value',
        name: '重量 (kg)',
        nameTextStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLabel: {
          fontSize: 11,
          color: 'var(--text-secondary, #7987a1)',
          formatter: (val: number) => {
            if (val >= 1e6) return (val / 1e6).toFixed(1) + 'M'
            if (val >= 1e3) return (val / 1e3).toFixed(1) + 'K'
            return val.toString()
          }
        },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'value',
        name: '金额 (USD)',
        nameTextStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLabel: {
          fontSize: 11,
          color: 'var(--text-secondary, #7987a1)',
          formatter: (val: number) => {
            if (val >= 1e6) return (val / 1e6).toFixed(1) + 'M'
            if (val >= 1e3) return (val / 1e3).toFixed(1) + 'K'
            return val.toString()
          }
        },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      series
    } as EChartsCoreOption
  })

  /** 运费+保险费趋势折线图：freight_usd 和 insurance_usd 按月聚合 */
  const freightTrendOption = computed<EChartsCoreOption | null>(() => {
    if (!hasDetailData.value) return null
    // 按月聚合
    const monthMap = new Map<string, { freight: number; insurance: number; count: number }>()
    for (const row of detailRows.value) {
      const month = (row.period || '').slice(0, 7) // YYYY-MM
      if (!month) continue
      if (!monthMap.has(month)) {
        monthMap.set(month, { freight: 0, insurance: 0, count: 0 })
      }
      const entry = monthMap.get(month)!
      entry.freight += row.freight_usd || 0
      entry.insurance += row.insurance_usd || 0
      entry.count += 1
    }

    const months = Array.from(monthMap.keys()).sort()
    if (months.length === 0) return null

    const freightData = months.map((m) => monthMap.get(m)!.freight)
    const insuranceData = months.map((m) => monthMap.get(m)!.insurance)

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
            const val =
              p.value != null
                ? '$' + Number(p.value).toLocaleString(undefined, { maximumFractionDigits: 0 })
                : '-'
            html += `<div style="margin:2px 0">${marker} ${name}: <strong>${val}</strong></div>`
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
      grid: { left: 56, right: 24, top: 48, bottom: 68 },
      xAxis: {
        type: 'category',
        data: months,
        axisLabel: {
          fontSize: 11,
          color: 'var(--text-secondary, #7987a1)',
          rotate: months.length > 30 ? 45 : 0,
          formatter: (value: string) => formatXAxisDate(value, months)
        },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'value',
        name: 'USD',
        nameTextStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLabel: {
          fontSize: 11,
          color: 'var(--text-secondary, #7987a1)',
          formatter: (val: number) => {
            if (val >= 1e6) return (val / 1e6).toFixed(1) + 'M'
            if (val >= 1e3) return (val / 1e3).toFixed(1) + 'K'
            return val.toString()
          }
        },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      dataZoom: [
        { type: 'slider', start: 0, end: 100, bottom: 4, height: 16 },
        { type: 'inside', start: 0, end: 100 }
      ],
      series: [
        {
          name: '运费 (Freight)',
          type: 'line',
          data: freightData,
          smooth: true,
          symbol: 'none',
          lineStyle: { width: 2, color: '#5470c6' },
          itemStyle: { color: '#5470c6' }
        },
        {
          name: '保险费 (Insurance)',
          type: 'line',
          data: insuranceData,
          smooth: true,
          symbol: 'none',
          lineStyle: { width: 2, color: '#ee6666' },
          itemStyle: { color: '#ee6666' }
        }
      ]
    } as EChartsCoreOption
  })
</script>

<style scoped lang="scss">
  .trade-detail-section {
    margin-top: 8px;
    overflow: hidden;
    border: 1px solid var(--art-gray-200, #e6eaeb);
    border-radius: 8px;
  }

  .trade-detail-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 12px 16px;
    cursor: pointer;
    user-select: none;
    background: var(--art-bg-secondary, #f8f9fb);
    transition: background 0.2s;

    &:hover {
      background: var(--art-gray-100, #f0f2f5);
    }
  }

  .trade-detail-title {
    font-size: 14px;
    font-weight: 600;
    color: var(--text-primary, #323251);
  }

  .trade-detail-toggle {
    font-size: 12px;
    color: var(--text-secondary, #7987a1);
  }

  .section-loading,
  .section-error,
  .section-empty {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 160px;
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
