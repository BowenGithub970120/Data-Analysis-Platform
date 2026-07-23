<!--
  DailySummarySection — 每日分州交易汇总 (B2)

  展示 USDA MARS Daily Summary 每日汇总数据：
  - 图表1：按 region 分组的价格热力图（x=date, y=region, 颜色=avg price）
  - 图表2：按 category 分组的 head_count 堆积柱状图（metric='head_count'）
  - 图表3：按 category 分组的 avg_weight 趋势折线图（metric='avg_weight'）
-->
<template>
  <div class="daily-summary-section-content" style="display: contents">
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
      <span class="empty-text">暂无每日汇总数据</span>
    </div>

    <!-- 数据态 -->
    <template v-else>
      <!-- 图表1: 按 region 分组的价格热力图 -->
      <ChartTableCard
        v-if="heatmapOption"
        title="各州价格热力图"
        :meta="{ frequency: '日度', source: 'USDA AMS MARS', unit: '$/cwt' }"
        :option="heatmapOption"
        height="420px"
        :hide-interpretation="true"
      />

      <!-- 图表2: 按 category 分组的 head_count 堆积柱状图 -->
      <ChartTableCard
        v-if="headCountBarOption"
        title="每日交易量（按类别堆积）"
        :meta="{ frequency: '日度', source: 'USDA AMS MARS', unit: '头' }"
        :option="headCountBarOption"
        height="380px"
        :hide-interpretation="true"
      />

      <!-- 图表3: 按 category 分组的 avg_weight 趋势折线图 -->
      <ChartTableCard
        v-if="weightTrendOption"
        title="平均体重趋势（按类别）"
        :meta="{ frequency: '日度', source: 'USDA AMS MARS', unit: 'lbs' }"
        :option="weightTrendOption"
        height="380px"
        :hide-interpretation="true"
      />
    </template>
  </div>
</template>

<script setup lang="ts">
  import { computed, onMounted, ref } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import { getDailySummary } from '@/api/market/mars-market'
  import type { DailySummaryRow } from '@/api/market/mars-market'
  import { formatTooltipDate, formatXAxisDate } from '@/utils/cattle-global/date-format'

  defineOptions({ name: 'DailySummarySection' })

  const loading = ref(true)
  const error = ref<string | null>(null)
  const rawData = ref<DailySummaryRow[]>([])

  const hasData = computed(() => rawData.value.length > 0)

  /** 获取每日汇总数据 */
  async function fetchData(): Promise<void> {
    loading.value = true
    error.value = null
    try {
      const res = await getDailySummary()
      if (res.success && res.data) {
        rawData.value = res.data
      } else {
        rawData.value = []
      }
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : '获取每日汇总数据失败'
      rawData.value = []
    } finally {
      loading.value = false
    }
  }

  onMounted(() => {
    fetchData()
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

  /** 按 metric 过滤并分组数据 */
  function filterByMetric(data: DailySummaryRow[], metric: string): DailySummaryRow[] {
    return data.filter((r) => r.metric === metric)
  }

  /**
   * 图表1: 按 region 分组的价格热力图
   * x轴 = date, y轴 = region, 颜色深浅 = avg value
   * 使用 metric='avg_price' 的数据
   */
  const heatmapOption = computed<EChartsCoreOption | null>(() => {
    const priceData = filterByMetric(rawData.value, 'avg_price')
    if (priceData.length === 0) return null

    // 按 (date, region) 聚合 value
    const regionSet = new Set<string>()
    const dateSet = new Set<string>()
    const cellMap = new Map<string, number>() // key: "date||region"

    for (const row of priceData) {
      const key = `${row.date}||${row.region}`
      const existing = cellMap.get(key)
      if (existing !== undefined) {
        cellMap.set(key, (existing + row.value) / 2)
      } else {
        cellMap.set(key, row.value)
      }
      dateSet.add(row.date)
      regionSet.add(row.region)
    }

    const dates = Array.from(dateSet).sort()
    const regions = Array.from(regionSet).sort()

    // 构建热力图数据: [dateIdx, regionIdx, value]
    const heatData: [number, number, number][] = []
    for (let di = 0; di < dates.length; di++) {
      for (let ri = 0; ri < regions.length; ri++) {
        const key = `${dates[di]}||${regions[ri]}`
        const val = cellMap.get(key)
        if (val !== undefined) {
          heatData.push([di, ri, val])
        }
      }
    }

    if (heatData.length === 0) return null

    const values = heatData.map((d) => d[2])
    const minVal = Math.min(...values)
    const maxVal = Math.max(...values)

    return {
      tooltip: {
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--art-gray-300, #e6eaeb)',
        textStyle: { color: 'var(--text-primary, #323251)' },
        formatter: (params: any) => {
          const p = Array.isArray(params) ? params[0] : params
          if (!p || p.data == null) return ''
          const di = p.data[0]
          const ri = p.data[1]
          const val = p.data[2]
          const dateLabel = dates[di] || ''
          const regionLabel = regions[ri] || ''
          return `<div style="font-weight:bold;margin-bottom:4px">${dateLabel}</div>
                  <div>${regionLabel}: <strong>$${Number(val).toFixed(2)}</strong></div>`
        }
      },
      grid: { left: 100, right: 48, top: 48, bottom: 60 },
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: {
          fontSize: 10,
          color: 'var(--text-secondary, #7987a1)',
          rotate: dates.length > 30 ? 45 : 0,
          formatter: (value: string) => formatXAxisDate(value, dates)
        },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'category',
        data: regions,
        axisLabel: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      visualMap: {
        min: minVal,
        max: maxVal,
        calculable: true,
        orient: 'horizontal',
        left: 'center',
        bottom: 4,
        textStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        inRange: {
          color: ['#f0f5ff', '#5470c6', '#1a3a7a']
        }
      },
      series: [
        {
          name: '均价',
          type: 'heatmap',
          data: heatData,
          label: {
            show: heatData.length <= 200,
            fontSize: 9,
            formatter: (params: any) => {
              const v = params.data?.[2]
              return v != null ? '$' + Number(v).toFixed(1) : ''
            }
          },
          emphasis: {
            itemStyle: { shadowBlur: 10, shadowColor: 'rgba(0,0,0,0.3)' }
          }
        }
      ]
    } as EChartsCoreOption
  })

  /**
   * 图表2: 按 category 分组的 head_count 堆积柱状图
   */
  const headCountBarOption = computed<EChartsCoreOption | null>(() => {
    const headData = filterByMetric(rawData.value, 'head_count')
    if (headData.length === 0) return null

    // 按 date + category 分组求和
    const catSet = new Set<string>()
    const dateSet = new Set<string>()
    const cellMap = new Map<string, number>() // key: "date||category"

    for (const row of headData) {
      const cat = row.category || 'Unknown'
      const key = `${row.date}||${cat}`
      cellMap.set(key, (cellMap.get(key) || 0) + row.value)
      dateSet.add(row.date)
      catSet.add(cat)
    }

    const dates = Array.from(dateSet).sort()
    const categories = Array.from(catSet).sort()

    const series = categories.map((cat, idx) => {
      const data = dates.map((d) => cellMap.get(`${d}||${cat}`) ?? 0)
      return {
        name: cat,
        type: 'bar' as const,
        data,
        stack: 'total',
        barMaxWidth: 24,
        itemStyle: { color: COLORS[idx % COLORS.length] },
        emphasis: { focus: 'series' as const }
      }
    })

    return {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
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
            const val = p.value != null ? Number(p.value).toLocaleString() + ' 头' : '-'
            html += `<div style="margin:2px 0">${marker} ${name}: <strong>${val}</strong></div>`
          }
          return html
        }
      },
      legend: {
        bottom: 40,
        type: 'plain',
        icon: 'circle',
        itemWidth: 8,
        itemHeight: 8,
        itemGap: 14,
        textStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' }
      },
      grid: { left: 48, right: 24, top: 48, bottom: 80 },
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: {
          fontSize: 10,
          color: 'var(--text-secondary, #7987a1)',
          rotate: dates.length > 30 ? 45 : 0,
          formatter: (value: string) => formatXAxisDate(value, dates)
        },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'value',
        name: '头',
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
      series
    } as EChartsCoreOption
  })

  /**
   * 图表3: 按 category 分组的 avg_weight 趋势折线图
   */
  const weightTrendOption = computed<EChartsCoreOption | null>(() => {
    const weightData = filterByMetric(rawData.value, 'avg_weight')
    if (weightData.length === 0) return null

    const catSet = new Set<string>()
    const dateSet = new Set<string>()
    const cellMap = new Map<string, number>() // key: "date||category"

    for (const row of weightData) {
      const cat = row.category || 'Unknown'
      const key = `${row.date}||${cat}`
      const existing = cellMap.get(key)
      if (existing !== undefined) {
        cellMap.set(key, (existing + row.value) / 2)
      } else {
        cellMap.set(key, row.value)
      }
      dateSet.add(row.date)
      catSet.add(cat)
    }

    const dates = Array.from(dateSet).sort()
    const categories = Array.from(catSet).sort()

    const series = categories.map((cat, idx) => {
      const data = dates.map((d) => cellMap.get(`${d}||${cat}`) ?? null)
      return {
        name: cat,
        type: 'line' as const,
        data,
        smooth: true,
        symbol: 'none' as const,
        lineStyle: { width: 2, color: COLORS[idx % COLORS.length] },
        itemStyle: { color: COLORS[idx % COLORS.length] }
      }
    })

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
            const val = p.value != null ? `${Number(p.value).toFixed(0)} lbs` : '-'
            html += `<div style="margin:2px 0">${marker} ${name}: <strong>${val}</strong></div>`
          }
          return html
        }
      },
      legend: {
        bottom: 40,
        type: 'plain',
        icon: 'circle',
        itemWidth: 8,
        itemHeight: 8,
        itemGap: 14,
        textStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' }
      },
      grid: { left: 48, right: 24, top: 48, bottom: 80 },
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
        name: 'lbs',
        nameTextStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLabel: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      dataZoom: [
        { type: 'slider', start: 0, end: 100, bottom: 4, height: 16 },
        { type: 'inside', start: 0, end: 100 }
      ],
      series
    } as EChartsCoreOption
  })
</script>

<style scoped lang="scss">
  .daily-summary-section-content {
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
