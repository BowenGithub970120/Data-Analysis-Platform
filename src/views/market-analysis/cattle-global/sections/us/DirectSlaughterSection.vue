<!--
  DirectSlaughterSection — 直接屠宰牛交易数据 (B1)

  展示 USDA MARS Direct Slaughter 直销屠宰数据：
  - 图表1：按 cattle_type 分组的 avg_price_cwt 折线图
  - 图表2：按 cattle_type 分组的 avg_weight_lbs 体重趋势折线图
  - 图表3：按 cattle_type 分组的 head_count 交易量堆积面积图
-->
<template>
  <div class="direct-slaughter-section-content" style="display: contents">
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
      <span class="empty-text">暂无直销屠宰数据</span>
    </div>

    <!-- 数据态 -->
    <template v-else>
      <!-- 图表1: 按 cattle_type 分组的 avg_price_cwt 折线图 -->
      <ChartTableCard
        v-if="priceChartOption"
        title="直销屠宰价格（按类别）"
        :meta="{ frequency: '日度', source: 'USDA AMS MARS', unit: '$/cwt' }"
        :option="priceChartOption"
        height="380px"
        :hide-interpretation="true"
      />

      <!-- 图表2: 按 cattle_type 分组的 avg_weight_lbs 体重趋势折线图 -->
      <ChartTableCard
        v-if="weightChartOption"
        title="直销屠宰体重趋势（按类别）"
        :meta="{ frequency: '日度', source: 'USDA AMS MARS', unit: 'lbs' }"
        :option="weightChartOption"
        height="380px"
        :hide-interpretation="true"
      />

      <!-- 图表3: 按 cattle_type 分组的 head_count 交易量堆积面积图 -->
      <ChartTableCard
        v-if="headCountChartOption"
        title="直销屠宰交易量（按类别）"
        :meta="{ frequency: '日度', source: 'USDA AMS MARS', unit: '头' }"
        :option="headCountChartOption"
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
  import { getDirectSlaughter } from '@/api/market/mars-market'
  import type { DirectSlaughterRow } from '@/api/market/mars-market'
  import { formatTooltipDate, formatXAxisDate } from '@/utils/cattle-global/date-format'

  defineOptions({ name: 'DirectSlaughterSection' })

  const loading = ref(true)
  const error = ref<string | null>(null)
  const rawData = ref<DirectSlaughterRow[]>([])

  const hasData = computed(() => rawData.value.length > 0)

  /** 获取直销屠宰数据 */
  async function fetchData(): Promise<void> {
    loading.value = true
    error.value = null
    try {
      const res = await getDirectSlaughter()
      if (res.success && res.data) {
        rawData.value = res.data
      } else {
        rawData.value = []
      }
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : '获取直销屠宰数据失败'
      rawData.value = []
    } finally {
      loading.value = false
    }
  }

  onMounted(() => {
    fetchData()
  })

  /** 按 cattle_type 分组，构建 date -> value 映射 */
  function groupByCattleType(
    data: DirectSlaughterRow[],
    valueKey: 'avg_price_cwt' | 'avg_weight_lbs' | 'head_count'
  ): { dates: string[]; types: string[]; typeMap: Map<string, Map<string, number>> } {
    const typeMap = new Map<string, Map<string, number>>()
    const dateSet = new Set<string>()

    for (const row of data) {
      const ct = row.cattle_type || 'Unknown'
      const date = row.date
      if (!typeMap.has(ct)) {
        typeMap.set(ct, new Map())
      }
      // 同日同类型取平均
      const dateMap = typeMap.get(ct)!
      const existing = dateMap.get(date)
      if (existing !== undefined) {
        dateMap.set(date, (existing + row[valueKey]) / 2)
      } else {
        dateMap.set(date, row[valueKey])
      }
      dateSet.add(date)
    }

    const dates = Array.from(dateSet).sort()
    const types = Array.from(typeMap.keys()).sort()
    return { dates, types, typeMap }
  }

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

  /** 图表1: 按 cattle_type 分组的 avg_price_cwt 折线图 */
  const priceChartOption = computed<EChartsCoreOption | null>(() => {
    if (!hasData.value) return null
    const { dates, types, typeMap } = groupByCattleType(rawData.value, 'avg_price_cwt')
    if (dates.length === 0) return null

    const series = types.map((ct, idx) => {
      const dateMap = typeMap.get(ct)!
      const data = dates.map((d) => dateMap.get(d) ?? null)
      return {
        name: ct,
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
            const val = p.value != null ? `$${Number(p.value).toFixed(2)}` : '-'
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
        name: '$/cwt',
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

  /** 图表2: 按 cattle_type 分组的 avg_weight_lbs 体重趋势折线图 */
  const weightChartOption = computed<EChartsCoreOption | null>(() => {
    if (!hasData.value) return null
    const { dates, types, typeMap } = groupByCattleType(rawData.value, 'avg_weight_lbs')
    if (dates.length === 0) return null

    const series = types.map((ct, idx) => {
      const dateMap = typeMap.get(ct)!
      const data = dates.map((d) => dateMap.get(d) ?? null)
      return {
        name: ct,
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

  /** 图表3: 按 cattle_type 分组的 head_count 交易量堆积面积图 */
  const headCountChartOption = computed<EChartsCoreOption | null>(() => {
    if (!hasData.value) return null
    const { dates, types, typeMap } = groupByCattleType(rawData.value, 'head_count')
    if (dates.length === 0) return null

    const series = types.map((ct, idx) => {
      const dateMap = typeMap.get(ct)!
      const data = dates.map((d) => dateMap.get(d) ?? null)
      return {
        name: ct,
        type: 'line' as const,
        data,
        smooth: true,
        symbol: 'none' as const,
        lineStyle: { width: 1.5, color: COLORS[idx % COLORS.length] },
        itemStyle: { color: COLORS[idx % COLORS.length] },
        stack: 'total',
        areaStyle: { color: COLORS[idx % COLORS.length] + '33' }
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
</script>

<style scoped lang="scss">
  .direct-slaughter-section-content {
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
